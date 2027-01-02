package com.meher.jawhar.data.api

import io.ktor.client.HttpClient
import io.ktor.client.call.body
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.plugins.timeout
import io.ktor.client.request.delete
import io.ktor.client.request.get
import io.ktor.client.request.parameter
import io.ktor.client.request.patch
import io.ktor.client.request.post
import io.ktor.client.request.setBody
import io.ktor.client.statement.bodyAsText
import io.ktor.http.ContentType
import io.ktor.http.HttpHeaders
import io.ktor.http.contentType
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonPrimitive

expect fun createHttpClient(): HttpClient

expect fun defaultApiBaseUrl(): String

expect suspend fun probeLocalBackend(timeoutMs: Int): Boolean

class ApiClient(val baseUrl: String = BackendConfig.url) {
    val http: HttpClient = createHttpClient()

    var currentBaseUrl: String = baseUrl
        private set

    var isUsingLocalBackend: Boolean = false
        private set

    suspend fun loadBaseUrl() {
        BackendConfig.load()
        if (!isUsingLocalBackend) currentBaseUrl = BackendConfig.url
    }

    suspend fun resolveBaseUrl() {
        loadBaseUrl()
        if (probeLocalBackend(1500)) {
            currentBaseUrl = defaultApiBaseUrl()
            isUsingLocalBackend = true
        } else {
            currentBaseUrl = BackendConfig.url
            isUsingLocalBackend = false
        }
    }

    suspend fun getSurahs(): List<SurahDto> =
        http.get("$currentBaseUrl/api/v1/quran/surahs").body<SurahListDto>().items

    suspend fun getSurah(surahId: Int): SurahDto =
        http.get("$currentBaseUrl/api/v1/quran/surahs/$surahId").body()

    suspend fun getVerseByRef(surah: Int, ayah: Int): VerseDto =
        http.get("$currentBaseUrl/api/v1/quran/surahs/$surah/verses/$ayah").body()

    suspend fun getVerse(verseId: Int): VerseDto =
        http.get("$currentBaseUrl/api/v1/quran/verses/$verseId").body()

    suspend fun getVerses(surahId: Int, page: Int = 1, pageSize: Int = 50): VerseListDto =
        http.get("$currentBaseUrl/api/v1/quran/verses?surah_id=$surahId&page=$page&page_size=$pageSize&include_features=false").body()

    suspend fun getVersesByJuz(juzNumber: Int, page: Int = 1, pageSize: Int = 50): VerseListDto =
        http.get("$currentBaseUrl/api/v1/quran/verses?juz_number=$juzNumber&page=$page&page_size=$pageSize&include_features=false").body()

    suspend fun listJuz(): JuzListResponseDto =
        http.get("$currentBaseUrl/api/v1/quran/juz").body()

    suspend fun analyze(word: String): AnalyzeResponseDto =
        http.post("$currentBaseUrl/api/v1/morphology/analyze") {
            contentType(ContentType.Application.Json)
            setBody(AnalyzeRequestDto(word))
        }.body()

    suspend fun analyzeFull(word: String, wordId: Int? = null): MorphologyAnalyzeResponseDto =
        http.post("$currentBaseUrl/api/v1/morphology/analyze") {
            contentType(ContentType.Application.Json)
            setBody(AnalyzeRequestDto(word, wordId))
        }.body()

    suspend fun segment(word: String): SegmentationDetailDto =
        http.get("$currentBaseUrl/api/v1/morphology/segment?word=$word").body()

    suspend fun listVerbForms(): List<VerbFormDto> =
        http.get("$currentBaseUrl/api/v1/morphology/forms").body()

    suspend fun conjugate(root: String, form: Int): ConjugateResponseDto =
        http.post("$currentBaseUrl/api/v1/morphology/conjugate") {
            contentType(ContentType.Application.Json)
            setBody(ConjugateRequestDto(root, form))
        }.body()

    suspend fun wordFamily(root: String): WordFamilyResponseDto =
        http.get("$currentBaseUrl/api/v1/morphology/word-family/$root").body()

    suspend fun patterns(): PatternsResponseDto =
        http.get("$currentBaseUrl/api/v1/morphology/patterns").body()

    suspend fun rootConcordance(root: String): RootConcordanceResponseDto =
        http.get("$currentBaseUrl/api/v1/morphology/roots/$root").body()

    fun close() = http.close()
}

suspend fun ApiClient.badges(): List<BadgeDto> =
    authorizedGet("$currentBaseUrl/api/v1/progress/badges").body<BadgeListResponseDto>().items

val apiJson = Json { ignoreUnknownKeys = true; isLenient = true }

object Session {
    var accessToken: String? = null
    var refreshToken: String? = null
    var userName: String? = null
    var userEmail: String? = null

    fun save(
        storage: com.meher.jawhar.data.storage.SettingsStorage,
        access: String?,
        refresh: String?,
        name: String?,
        email: String? = null,
    ) {
        accessToken = access
        refreshToken = refresh
        userName = name
        if (email != null) userEmail = email

        storage.putString("auth.access_token", access)
        storage.putString("auth.refresh_token", refresh)
        storage.putString("auth.user_name", name)
        if (email != null) storage.putString("auth.user_email", email)
    }

    fun load(storage: com.meher.jawhar.data.storage.SettingsStorage) {
        accessToken = storage.getString("auth.access_token")
        refreshToken = storage.getString("auth.refresh_token")
        userName = storage.getString("auth.user_name")
        userEmail = storage.getString("auth.user_email")
    }

    fun clear() {
        clear(com.meher.jawhar.data.AppState.storage)
    }

    fun clear(storage: com.meher.jawhar.data.storage.SettingsStorage) {
        accessToken = null
        refreshToken = null
        userName = null
        userEmail = null
        storage.remove("auth.access_token")
        storage.remove("auth.refresh_token")
        storage.remove("auth.user_name")
        storage.remove("auth.user_email")
    }
}

object AuthApi {
    suspend fun login(api: ApiClient, email: String, password: String): AuthResponseDto {
        val res: AuthResponseDto = api.http.post("${api.currentBaseUrl}/api/v1/auth/login") {
            contentType(ContentType.Application.Json)
            setBody(LoginRequestDto(email, password))
        }.body()
        Session.save(com.meher.jawhar.data.AppState.storage, res.tokens.access_token, res.tokens.refresh_token, res.user.name, res.user.email)
        com.meher.jawhar.data.AppState.updateOnboardingCompleted(true)
        return res
    }

    suspend fun forgotPassword(api: ApiClient, email: String) {
        api.http.post("${api.currentBaseUrl}/api/v1/auth/forgot-password") {
            contentType(ContentType.Application.Json)
            setBody(ForgotPasswordRequestDto(email))
        }
    }

    suspend fun resetPassword(api: ApiClient, email: String, code: String, newPassword: String) {
        api.http.post("${api.currentBaseUrl}/api/v1/auth/reset-password") {
            contentType(ContentType.Application.Json)
            setBody(ResetPasswordRequestDto(email, code, newPassword))
        }
    }

    suspend fun deleteAccount(api: ApiClient, password: String) {
        api.authorizedPost("${api.currentBaseUrl}/api/v1/auth/delete-account", DeleteAccountRequestDto(password))
    }

    suspend fun register(api: ApiClient, email: String, name: String, password: String): AuthResponseDto {
        val res: AuthResponseDto = api.http.post("${api.currentBaseUrl}/api/v1/auth/register") {
            contentType(ContentType.Application.Json)
            setBody(RegisterRequestDto(email = email, name = name, password = password))
        }.body()
        Session.save(com.meher.jawhar.data.AppState.storage, res.tokens.access_token, res.tokens.refresh_token, res.user.name, res.user.email)
        com.meher.jawhar.data.AppState.updateOnboardingCompleted(true)
        return res
    }

    suspend fun refresh(api: ApiClient): TokenDto {
        val refreshToken = Session.refreshToken ?: throw IllegalStateException("No refresh token")
        val res: TokenDto = api.http.post("${api.currentBaseUrl}/api/v1/auth/refresh") {
            contentType(ContentType.Application.Json)
            setBody(RefreshTokenRequestDto(refreshToken))
        }.body()
        Session.save(com.meher.jawhar.data.AppState.storage, res.access_token, res.refresh_token, Session.userName, Session.userEmail)
        return res
    }

    suspend fun logout(api: ApiClient): MessageResponseDto {
        val refreshToken = Session.refreshToken
        val accessToken = Session.accessToken
        return try {
            if (accessToken != null) {
                api.http.post("${api.currentBaseUrl}/api/v1/auth/logout") {
                    headers.append(HttpHeaders.Authorization, "Bearer $accessToken")
                    contentType(ContentType.Application.Json)
                    setBody(RefreshTokenRequestDto(refreshToken ?: ""))
                }.body()
            } else {
                MessageResponseDto("Logged out")
            }
        } finally {
            Session.clear()
        }
    }
}

suspend fun extractErrorMessage(e: Throwable, fallback: String): String {
    if (e is io.ktor.client.plugins.ResponseException) {
        val status = e.response.status.value
        val parsed = try {
            val body = e.response.bodyAsText()
            val element = apiJson.parseToJsonElement(body)
            if (element is JsonObject && element.containsKey("detail")) {
                val detail = element["detail"]
                when {
                    detail is JsonPrimitive && detail.isString -> detail.content
                    detail is JsonArray -> {
                        detail.mapNotNull { item ->
                            (item as? JsonObject)?.get("msg")?.jsonPrimitive?.content
                        }.joinToString(". ").ifEmpty { null }
                    }
                    else -> null
                }
            } else null
        } catch (_: Exception) {
            null
        }
        if (parsed != null) return parsed
        if (status >= 500) return "Server error ($status). Please try again later."
        return fallback
    }
    val msg = e.message ?: ""
    return when {
        msg.contains("ConnectException", ignoreCase = true) ||
            msg.contains("Failed to connect", ignoreCase = true) ||
            msg.contains("UnknownHostException", ignoreCase = true) ||
            msg.contains("UnresolvedAddressException", ignoreCase = true) ->
            "Cannot connect to server. Please check your internet connection."
        msg.contains("SocketTimeoutException", ignoreCase = true) ||
            msg.contains("Timeout", ignoreCase = true) ->
            "Server took too long to respond. Please try again."
        else -> fallback
    }
}

private suspend fun ApiClient.authorizedRequest(
    block: suspend () -> io.ktor.client.statement.HttpResponse,
): io.ktor.client.statement.HttpResponse {
    return try {
        block()
    } catch (e: io.ktor.client.plugins.ResponseException) {
        if (e.response.status.value == 401 && Session.refreshToken != null) {
            try {
                AuthApi.refresh(this)
            } catch (_: Exception) {
                Session.clear()
                throw e
            }
            block()
        } else {
            throw e
        }
    }
}

suspend fun ApiClient.authorizedGet(url: String): io.ktor.client.statement.HttpResponse =
    authorizedRequest {
        http.get(url) {
            Session.accessToken?.let { headers.append(HttpHeaders.Authorization, "Bearer $it") }
        }
    }

suspend fun ApiClient.authorizedPost(url: String, body: Any): io.ktor.client.statement.HttpResponse =
    authorizedRequest {
        http.post(url) {
            Session.accessToken?.let { headers.append(HttpHeaders.Authorization, "Bearer $it") }
            contentType(ContentType.Application.Json)
            setBody(body)
        }
    }

suspend fun ApiClient.authorizedPatch(url: String, body: Any): io.ktor.client.statement.HttpResponse =
    authorizedRequest {
        http.patch(url) {
            Session.accessToken?.let { headers.append(HttpHeaders.Authorization, "Bearer $it") }
            contentType(ContentType.Application.Json)
            setBody(body)
        }
    }

suspend fun ApiClient.authorizedDelete(url: String): io.ktor.client.statement.HttpResponse =
    authorizedRequest {
        http.delete(url) {
            Session.accessToken?.let { headers.append(HttpHeaders.Authorization, "Bearer $it") }
        }
    }

suspend fun ApiClient.me(): UserDto =
    authorizedGet("$currentBaseUrl/api/v1/auth/me").body()

suspend fun ApiClient.updateProfile(req: UserUpdateRequestDto): UserDto =
    authorizedPatch("$currentBaseUrl/api/v1/auth/me", req).body()

// ---------- SRS ----------

suspend fun ApiClient.srsCreateCard(
    itemType: String,
    front: String,
    back: String,
    hint: String? = null,
    wordId: Int? = null,
    deckId: Int? = null,
    surahNumber: Int? = null,
    ayahNumber: Int? = null,
): SrsCardDto =
    authorizedPost("$currentBaseUrl/api/v1/srs/cards", SrsCardCreateDto(itemType, front, back, hint, wordId, deckId, surahNumber, ayahNumber)).body()

suspend fun ApiClient.srsDue(deckId: Int? = null): List<SrsCardDto> {
    val q = if (deckId != null) "?deck_id=$deckId" else ""
    return authorizedGet("$currentBaseUrl/api/v1/srs/due$q").body<SrsDueDto>().cards.map { card ->
        card.copy(new_card = card.state == "new")
    }
}

suspend fun ApiClient.srsReview(cardId: Int, rating: Int): SrsReviewResponseDto =
    authorizedPost("$currentBaseUrl/api/v1/srs/review", SrsReviewRequestDto(cardId, rating, null)).body()

suspend fun ApiClient.srsStats(): SrsStatsDto =
    authorizedGet("$currentBaseUrl/api/v1/srs/stats").body()

suspend fun ApiClient.srsDeleteCard(cardId: Int) =
    authorizedDelete("$currentBaseUrl/api/v1/srs/cards/$cardId")

suspend fun ApiClient.srsSuspend(cardId: Int): SrsCardDto =
    authorizedPost("$currentBaseUrl/api/v1/srs/cards/$cardId/suspend", JsonObject(emptyMap())).body()

suspend fun ApiClient.srsUnsuspend(cardId: Int): SrsCardDto =
    authorizedPost("$currentBaseUrl/api/v1/srs/cards/$cardId/unsuspend", JsonObject(emptyMap())).body()

suspend fun ApiClient.srsUndo(reviewLogId: Int): SrsUndoResponseDto =
    authorizedPost("$currentBaseUrl/api/v1/srs/reviews/$reviewLogId/undo", JsonObject(emptyMap())).body()

suspend fun ApiClient.srsReviewLog(cardId: Int? = null, limit: Int = 20): List<SrsReviewLogDto> {
    val params = buildList {
        if (cardId != null) add("card_id=$cardId")
        add("limit=$limit")
    }.joinToString("&")
    return authorizedGet("$currentBaseUrl/api/v1/srs/review-log?$params").body()
}

suspend fun ApiClient.srsCaps(): SrsCapsDto =
    authorizedGet("$currentBaseUrl/api/v1/srs/caps").body()

// ---------- Decks ----------

suspend fun ApiClient.getDecks(): List<DeckDto> =
    authorizedGet("$currentBaseUrl/api/v1/decks").body<DeckListDto>().items

suspend fun ApiClient.provisionStarterDeck(): DeckDto =
    authorizedPost("$currentBaseUrl/api/v1/decks/starter", kotlinx.serialization.json.JsonObject(emptyMap())).body()

suspend fun ApiClient.deckDetail(deckId: Int): DeckDetailResponseDto =
    authorizedGet("$currentBaseUrl/api/v1/decks/$deckId").body()

suspend fun ApiClient.createDeck(name: String): DeckDto =
    authorizedPost("$currentBaseUrl/api/v1/decks", DeckCreateDto(name)).body()

suspend fun ApiClient.addWordToDeck(deckId: Int, wordId: Int): DeckWordAddResponseDto =
    authorizedPost("$currentBaseUrl/api/v1/decks/$deckId/words", AddWordRequestDto(wordId)).body()

suspend fun ApiClient.addWordsToDeckBulk(deckId: Int, wordIds: List<Int>): DeckWordAddResponseDto =
    authorizedPost("$currentBaseUrl/api/v1/decks/$deckId/words/bulk", BulkAddWordsRequestDto(wordIds)).body()

suspend fun ApiClient.deleteDeck(deckId: Int) =
    authorizedDelete("$currentBaseUrl/api/v1/decks/$deckId")

// ---------- Quran ----------

suspend fun ApiClient.search(q: String, page: Int = 1, pageSize: Int = 20): QuranSearchResponseDto =
    http.get("$currentBaseUrl/api/v1/quran/search") {
        parameter("q", q)
        parameter("page", page)
        parameter("page_size", pageSize)
    }.body()

suspend fun ApiClient.roots(minCount: Int? = null, posTag: String? = null, surahNumber: Int? = null, limit: Int = 50): RootRankResponseDto {
    val params = buildList {
        if (minCount != null) add("min_count=$minCount")
        if (posTag != null) add("pos_tag=$posTag")
        if (surahNumber != null) add("surah_number=$surahNumber")
        add("limit=$limit")
    }.joinToString("&")
    return http.get("$currentBaseUrl/api/v1/quran/roots?$params").body()
}

// ---------- Bookmarks ----------

suspend fun ApiClient.createBookmark(verseId: Int, note: String? = null, collection: String? = null): BookmarkResponseDto =
    authorizedPost("$currentBaseUrl/api/v1/bookmarks", BookmarkCreateDto(verseId, note, collection)).body()

suspend fun ApiClient.listBookmarks(collection: String? = null): BookmarkListResponseDto {
    val params = if (collection != null) "?collection=$collection" else ""
    return authorizedGet("$currentBaseUrl/api/v1/bookmarks$params").body<BookmarkListResponseDto>()
}

suspend fun ApiClient.deleteBookmark(bookmarkId: Int) =
    authorizedDelete("$currentBaseUrl/api/v1/bookmarks/$bookmarkId")

// ---------- Nahw ----------

suspend fun ApiClient.nahwWord(wordId: Int): WordGrammarDto =
    http.get("$currentBaseUrl/api/v1/nahw/word/$wordId").body()

suspend fun ApiClient.nahwVerse(surah: Int, ayah: Int): NahwVerseResponseDto =
    http.get("$currentBaseUrl/api/v1/nahw/verse/$surah/$ayah").body()

suspend fun ApiClient.nahwParse(
    text: String,
    isQuranic: Boolean = false,
    parser: String? = null,
): NahwParseResponseDto =
    http.post("$currentBaseUrl/api/v1/nahw/parse") {
        contentType(ContentType.Application.Json)
        timeout { requestTimeoutMillis = 120_000 }
        setBody(NahwParseRequestDto(text, isQuranic, parser))
    }.body()

suspend fun ApiClient.nahwParsers(): NahwParsersResponseDto =
    http.get("$currentBaseUrl/api/v1/nahw/parsers").body()

suspend fun ApiClient.nahwExplain(wordId: Int): NahwExplainResponseDto =
    authorizedGet("$currentBaseUrl/api/v1/nahw/explain/$wordId").body()

// ---------- Tutor ----------

suspend fun ApiClient.tutorChat(message: String, sessionId: Int?, reference: TutorReferenceDto?): TutorChatResponseDto =
    authorizedPost("$currentBaseUrl/api/v1/tutor/chat", TutorChatRequestDto(message, sessionId, reference)).body()

suspend fun ApiClient.tutorSessions(): TutorSessionListDto =
    authorizedGet("$currentBaseUrl/api/v1/tutor/sessions").body()

suspend fun ApiClient.tutorDeleteSession(sessionId: Int) =
    authorizedDelete("$currentBaseUrl/api/v1/tutor/sessions/$sessionId")

suspend fun ApiClient.tutorSession(sessionId: Int): TutorSessionDetailDto =
    authorizedGet("$currentBaseUrl/api/v1/tutor/sessions/$sessionId").body()

// ---------- Learning Path ----------

suspend fun ApiClient.pathPlan(level: String? = null): PathPlanResponseDto =
    authorizedGet("$currentBaseUrl/api/v1/path/plan" + if (level != null) "?level=$level" else "").body()

suspend fun ApiClient.placementTest(): PlacementTestDto =
    authorizedGet("$currentBaseUrl/api/v1/path/assess").body()

suspend fun ApiClient.submitPlacement(answers: List<QuizAnswerRequestDto>): PlacementResultDto =
    authorizedPost("$currentBaseUrl/api/v1/path/assess", QuizSubmitRequestDto(answers)).body()

suspend fun ApiClient.pathLessons(module: String? = null, status: String? = null): LessonListResponseDto {
    val params = buildList {
        if (module != null) add("module=$module")
        if (status != null) add("status=$status")
    }.joinToString("&")
    val q = if (params.isEmpty()) "" else "?$params"
    return authorizedGet("$currentBaseUrl/api/v1/path/lessons$q").body()
}

suspend fun ApiClient.pathLesson(lessonId: Int): LessonDetailResponseDto =
    authorizedGet("$currentBaseUrl/api/v1/path/lessons/$lessonId").body()

suspend fun ApiClient.pathComplete(lessonId: Int): LessonCompleteResponseDto =
    authorizedPost("$currentBaseUrl/api/v1/path/lessons/$lessonId/complete", JsonObject(emptyMap())).body()

suspend fun ApiClient.pathStartQuiz(lessonId: Int): QuizStartResponseDto =
    authorizedPost("$currentBaseUrl/api/v1/path/lessons/$lessonId/quiz", JsonObject(emptyMap())).body()

suspend fun ApiClient.pathSubmitQuiz(attemptId: Int, answers: List<QuizAnswerRequestDto>): QuizSubmitResponseDto =
    authorizedPost("$currentBaseUrl/api/v1/path/quiz/$attemptId/submit", QuizSubmitRequestDto(answers)).body()

suspend fun ApiClient.pathProgress(): PathProgressResponseDto =
    authorizedGet("$currentBaseUrl/api/v1/path/progress").body()

// ---------- Curriculum ----------

suspend fun ApiClient.curriculumConcepts(): ConceptListResponseDto =
    authorizedGet("$currentBaseUrl/api/v1/curriculum/concepts").body()

suspend fun ApiClient.curriculumConcept(slug: String): ConceptDetailResponseDto =
    authorizedGet("$currentBaseUrl/api/v1/curriculum/concepts/$slug").body()

suspend fun ApiClient.curriculumPractice(slug: String): PracticeResponseDto =
    authorizedPost("$currentBaseUrl/api/v1/curriculum/concepts/$slug/practice", JsonObject(emptyMap())).body()

suspend fun ApiClient.curriculumAnswer(exerciseId: Int, optionId: String): ExerciseAnswerResponseDto =
    authorizedPost("$currentBaseUrl/api/v1/curriculum/exercises/$exerciseId/answer", ExerciseAnswerRequestDto(optionId)).body()

suspend fun ApiClient.curriculumGoal(surahNumber: Int): SurahGoalResponseDto =
    authorizedGet("$currentBaseUrl/api/v1/curriculum/goals/$surahNumber").body()

// ---------- Health ----------

suspend fun ApiClient.health(): HealthResponseDto =
    http.get("$currentBaseUrl/api/v1/health").body()

suspend fun ApiClient.healthReady(): SimpleProbeResponseDto =
    http.get("$currentBaseUrl/api/v1/health/ready").body()

suspend fun ApiClient.healthLive(): SimpleProbeResponseDto =
    http.get("$currentBaseUrl/api/v1/health/live").body()

// ---------- SRS DTOs (request bodies not yet in ApiModels) ----------

@Serializable
data class SrsCardCreateDto(
    val item_type: String,
    val front: String,
    val back: String,
    val hint: String? = null,
    val word_id: Int? = null,
    val deck_id: Int? = null,
    val surah_number: Int? = null,
    val ayah_number: Int? = null,
)

private object AdminSessionState {
    var role: String? = null
}

var Session.role: String?
    get() = AdminSessionState.role
    set(value) {
        AdminSessionState.role = value
    }

val Session.isAdmin: Boolean get() = role == "admin"

fun Session.clearRole() {
    AdminSessionState.role = null
}

suspend fun ApiClient.adminUsers(limit: Int = 50, offset: Int = 0): AdminUserListDto =
    authorizedGet("$currentBaseUrl/api/v1/admin/users?limit=$limit&offset=$offset").body()

suspend fun ApiClient.adminLessons(limit: Int = 50, offset: Int = 0): AdminLessonListDto =
    authorizedGet("$currentBaseUrl/api/v1/admin/content/lessons?limit=$limit&offset=$offset").body()

suspend fun ApiClient.adminAudit(limit: Int = 50, offset: Int = 0): AdminAuditListDto =
    authorizedGet("$currentBaseUrl/api/v1/admin/audit?limit=$limit&offset=$offset").body()

suspend fun ApiClient.adminSetLessonVisibility(
    lessonId: Int,
    visible: Boolean,
): AdminLessonItemDto =
    authorizedPatch(
        "$currentBaseUrl/api/v1/admin/content/lessons/$lessonId/visibility",
        LessonVisibilityRequestDto(visible),
    ).body()

suspend fun ApiClient.currentRole(): String =
    authorizedGet("$currentBaseUrl/api/v1/auth/me").body<RoleOnlyDto>().role

fun notificationSettingsPatch(
    inAppEnabled: Boolean? = null,
    emailEnabled: Boolean? = null,
    pushEnabled: Boolean? = null,
    reminderTime: String? = null,
    includeReminderTime: Boolean = false,
): JsonObject = kotlinx.serialization.json.buildJsonObject {
    inAppEnabled?.let { put("in_app_enabled", kotlinx.serialization.json.JsonPrimitive(it)) }
    emailEnabled?.let { put("email_enabled", kotlinx.serialization.json.JsonPrimitive(it)) }
    pushEnabled?.let { put("push_enabled", kotlinx.serialization.json.JsonPrimitive(it)) }
    if (includeReminderTime) {
        if (reminderTime != null) {
            put("reminder_time", kotlinx.serialization.json.JsonPrimitive(reminderTime))
        } else {
            put("reminder_time", kotlinx.serialization.json.JsonNull)
        }
    }
}

suspend fun ApiClient.notificationSettings(): NotificationSettingsDto =
    authorizedGet("$currentBaseUrl/api/v1/notifications/settings").body()

suspend fun ApiClient.updateNotificationSettings(body: JsonObject): NotificationSettingsDto =
    authorizedPatch("$currentBaseUrl/api/v1/notifications/settings", body).body()

suspend fun ApiClient.notifications(limit: Int = 50): NotificationListDto =
    authorizedGet("$currentBaseUrl/api/v1/notifications?limit=$limit").body()

suspend fun ApiClient.markNotificationRead(notificationId: Int): NotificationDto =
    authorizedPost("$currentBaseUrl/api/v1/notifications/$notificationId/read", JsonObject(emptyMap())).body()

suspend fun ApiClient.deleteNotification(notificationId: Int) =
    authorizedDelete("$currentBaseUrl/api/v1/notifications/$notificationId")
suspend fun ApiClient.progressSummary(): ProgressSummaryDto =
    authorizedGet("$currentBaseUrl/api/v1/progress/summary").body()

suspend fun ApiClient.leaderboard(period: String = "weekly", limit: Int = 20): LeaderboardResponseDto =
    authorizedGet("$currentBaseUrl/api/v1/progress/leaderboard?period=$period&limit=$limit").body()

suspend fun ApiClient.dailyChallenge(): DailyChallengeResponseDto =
    authorizedGet("$currentBaseUrl/api/v1/challenges/daily").body()

suspend fun ApiClient.completeDailyChallenge(
    challengeKey: String,
    optionId: String,
): DailyChallengeCompleteResponseDto =
    authorizedPost(
        "$currentBaseUrl/api/v1/challenges/daily/complete",
        DailyChallengeCompleteRequestDto(challengeKey, optionId),
    ).body()
