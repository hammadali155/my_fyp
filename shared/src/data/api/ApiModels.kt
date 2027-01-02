package com.meher.jawhar.data.api

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject

@Serializable
data class SurahDto(
    val id: Int,
    val number: Int,
    val name_arabic: String,
    val name_transliteration: String,
    val name_english: String,
    val revelation_place: String? = null,
    val verse_count: Int,
)

@Serializable
data class WordDto(
    val id: Int,
    val position: Int,
    val text_uthmani: String,
    val text_imlaei: String? = null,
    val translation_en: String? = null,
    val transliteration: String? = null,
    val root: String? = null,
    val lemma: String? = null,
    val pos_tag: String? = null,
    val pattern: String? = null,
    val tense: String? = null,
    val voice: String? = null,
    val gender: String? = null,
    val number: String? = null,
    val person: String? = null,
    val features_json: Map<String, JsonElement>? = null,
)

@Serializable
data class VerseDto(
    val id: Int,
    val surah_id: Int,
    val ayah_number: Int,
    val text_uthmani: String,
    val text_imlaei: String? = null,
    val translation_en: String? = null,
    val translation_ur: String? = null,
    val words: List<WordDto> = emptyList(),
)

@Serializable
data class SurahListDto(val items: List<SurahDto>, val total: Int)

@Serializable
data class VerseListDto(val items: List<VerseDto>, val total: Int, val surah: SurahDto? = null)

@Serializable
data class AnalyzeRequestDto(val word: String, val word_id: Int? = null)

@Serializable
data class AnalyzeResponseDto(
    val word: String,
    val normalized: String? = null,
    val root: String? = null,
    val lemma: String? = null,
    val pos_tag: String? = null,
    val pos_label: String? = null,
    val pattern: String? = null,
    val feature_labels: List<String> = emptyList(),
    val detected_form: VerbFormDto? = null,
    val source: String? = null,
    val is_quranic: Boolean? = null,
)

@Serializable
data class SegmentationDto(val original: String, val normalized: String, val stem: String)

@Serializable
data class LoginRequestDto(val email: String, val password: String)

@Serializable
data class TokenDto(
    val access_token: String,
    val refresh_token: String,
    val token_type: String = "bearer",
    val expires_in: Int = 0,
)

@Serializable
data class AuthResponseDto(val user: UserDto, val tokens: TokenDto)

@Serializable
data class UserDto(
    val id: Int,
    val email: String,
    val name: String,
    val level: String? = null,
    val streak_days: Int = 0,
    val xp: Int = 0,
    val created_at: String? = null,
)

@Serializable
data class SrsCardDto(
    val id: Int,
    val item_type: String,
    val front: String,
    val back: String,
    val hint: String? = null,
    val word_id: Int? = null,
    val deck_id: Int? = null,
    val state: String,
    val new_card: Boolean = false,
    val suspended: Boolean = false,
    val word_root: String? = null,
    val word_pattern: String? = null,
    val word_pos_tag: String? = null,
    val transliteration: String? = null,
    val example_surah_number: Int? = null,
    val example_ayah_number: Int? = null,
    val example_ayah_text: String? = null,
    val example_ayah_translation: String? = null,
)

@Serializable
data class SrsDueDto(
    val cards: List<SrsCardDto> = emptyList(),
    val total: Int = 0,
    val new_count: Int = 0,
    val learning_count: Int = 0,
    val review_count: Int = 0,
)

@Serializable
data class SrsReviewRequestDto(val card_id: Int, val rating: Int, val review_duration_ms: Int? = null)

@Serializable
data class SrsReviewResponseDto(
    val review_log_id: Int = 0,
    val card_id: Int,
    val new_state: String,
    val new_interval_days: Int,
    val new_ease_factor: Float,
    val next_due: String,
)

@Serializable
data class SrsStatsDto(val total_cards: Int, val new_cards: Int, val learning_cards: Int, val review_cards: Int, val graduated_cards: Int, val reviews_today: Int, val streak_days: Int, val due_now: Int)

@Serializable
data class SrsUndoResponseDto(
    val review_log_id: Int,
    val card_id: Int,
    val undone: Boolean,
    val restored_state: String,
    val restored_due_date: String,
)

@Serializable
data class SrsReviewLogDto(
    val id: Int,
    val card_id: Int,
    val rating: Int,
    val reviewed_at: String,
    val undone: Boolean,
    val new_state: String? = null,
)

@Serializable
data class SrsCapsDto(
    val daily_new_cards_limit: Int,
    val new_cards_seen_today: Int,
    val new_cards_remaining_today: Int,
)

@Serializable
data class DeckStateCountsDto(val new: Int = 0, val learning: Int = 0, val review: Int = 0, val graduated: Int = 0)

@Serializable
data class DeckDto(
    val id: Int,
    val name: String,
    val is_default: Boolean = false,
    val counts: DeckStateCountsDto = DeckStateCountsDto(),
    val total_cards: Int = 0,
) {
    val card_count: Int get() = total_cards
    val due_count: Int get() = counts.new + counts.learning + counts.review
}

@Serializable
data class DeckListDto(val items: List<DeckDto>, val total: Int)

@Serializable
data class DeckDetailResponseDto(
    val id: Int,
    val name: String,
    val is_default: Boolean = false,
    val counts: DeckStateCountsDto = DeckStateCountsDto(),
    val total_cards: Int = 0,
    val cards: List<SrsCardDto> = emptyList(),
)

@Serializable
data class QuranSearchResponseDto(val query: String, val total: Int, val items: List<SearchItemDto>)

@Serializable
data class SearchItemDto(
    val surah_number: Int,
    val surah_name_english: String,
    val surah_name: String? = null,
    val ayah_number: Int,
    val text_uthmani: String,
    val translation_en: String? = null,
    val translation_ur: String? = null,
    val matched_field: String? = null,
)

@Serializable
data class RootRankResponseDto(val items: List<RootRankItemDto>, val total: Int)

@Serializable
data class RootRankItemDto(val root: String, val occurrence_count: Int)

@Serializable
data class ConjugationRowDto(
    val pronoun: String,
    val pronoun_en: String,
    val form: String,
)

@Serializable
data class ConjugationTableDto(
    val tense: String,
    val voice: String,
    val label: String,
    val rows: List<ConjugationRowDto> = emptyList(),
)

@Serializable
data class ConjugateResponseDto(
    val root: String,
    val form: Int,
    val supported: Boolean,
    val unsupported_reason: String? = null,
    val root_type: String? = null,
    val verified: Boolean = false,
    val disclaimer: String? = null,
    val past: String? = null,
    val present: String? = null,
    val imperative: String? = null,
    val verbal_noun_pattern: String? = null,
    val form_name: String? = null,
    val tables: List<ConjugationTableDto> = emptyList(),
    val notes: List<String> = emptyList(),
)

@Serializable
data class WordFamilyResponseDto(val root: String, val total_occurrences: Int, val groups: List<WordFamilyGroupDto>)

@Serializable
data class WordFamilyGroupDto(val pos_tag: String? = null, val lemma: String? = null, val count: Int, val example: PatternExampleDto? = null)

@Serializable
data class PatternExampleDto(val surah_number: Int, val ayah_number: Int, val word_position: Int, val word_text: String, val lemma: String? = null)

@Serializable
data class PatternsResponseDto(val verb_forms: List<VerbFormDto>, val noun_patterns: List<NounPatternDto>)

@Serializable
data class VerbFormDto(val form_number: Int, val name: String, val pattern_past: String, val pattern_present: String, val verbal_noun: String, val description: String)

@Serializable
data class NounPatternDto(val pattern: String, val name: String, val example: PatternExampleDto? = null)

@Serializable
data class BadgeDto(
    val slug: String,
    val label: String,
    val icon: String? = null,
    val earned: Boolean,
    val earned_at: String? = null,
) {
    val name: String get() = label
    val description: String get() = slug.replace("_", " ").replaceFirstChar { it.uppercase() }
    val unlocked: Boolean get() = earned
}

@Serializable
data class BadgeListResponseDto(val items: List<BadgeDto>, val total: Int, val earned_count: Int)

@Serializable
data class ConjugateRequestDto(val root: String, val form: Int)

@Serializable
data class RegisterRequestDto(
    val email: String,
    val name: String,
    val password: String,
    val native_lang: String = "en",
    val ui_lang: String = "en",
    val level: String = "beginner",
)

@Serializable
data class RefreshTokenRequestDto(val refresh_token: String)

@Serializable
data class UserUpdateRequestDto(
    val name: String? = null,
    val native_lang: String? = null,
    val ui_lang: String? = null,
    val level: String? = null,
    val learning_goal: String? = null,
)

@Serializable
data class MessageResponseDto(val message: String)

// ---------- Bookmarks ----------

@Serializable
data class BookmarkCreateDto(val verse_id: Int, val note: String? = null, val collection: String? = null)

@Serializable
data class BookmarkResponseDto(
    val id: Int,
    val verse_id: Int,
    val note: String? = null,
    val collection: String? = null,
    val created_at: String,
    val updated_at: String,
    val surah_number: Int? = null,
    val ayah_number: Int? = null,
    val text_uthmani: String? = null,
    val translation_en: String? = null,
)

@Serializable
data class BookmarkListResponseDto(val items: List<BookmarkResponseDto>, val total: Int)

@Serializable
data class JuzSummaryItemDto(
    val juz_number: Int,
    val start_surah_number: Int,
    val start_surah_name: String,
    val start_ayah_number: Int,
    val end_surah_number: Int,
    val end_surah_name: String,
    val end_ayah_number: Int,
    val verse_count: Int,
)

@Serializable
data class JuzListResponseDto(val items: List<JuzSummaryItemDto>, val total: Int)

// ---------- Decks ----------

@Serializable
data class DeckCreateDto(val name: String)

@Serializable
data class AddWordRequestDto(val word_id: Int)

@Serializable
data class BulkAddWordsRequestDto(val word_ids: List<Int>)

@Serializable
data class DeckWordAddResponseDto(val added: Int, val skipped_duplicates: Int, val card_ids: List<Int>)

// ---------- Morphology (extra fields not in existing DTOs) ----------

@Serializable
data class CliticDetailDto(val clitic: String, val meaning: String, val type: String)

@Serializable
data class SegmentationDetailDto(
    val original: String,
    val normalized: String,
    val prefix: CliticDetailDto?,
    val stem: String,
    val suffix: CliticDetailDto?,
)

@Serializable
data class MorphologyAnalyzeResponseDto(
    val word: String,
    val normalized: String,
    val segmentation: SegmentationDetailDto?,
    val root: String?,
    val lemma: String?,
    val pos_tag: String?,
    val pos_label: String? = null,
    val detected_form: VerbFormDto?,
    val is_quranic: Boolean,
    val source: String?,
    val pattern: String?,
    val feature_labels: List<String> = emptyList(),
    val features_json: Map<String, JsonElement>?,
)

@Serializable
data class LemmaCountDto(val lemma: String, val count: Int)

@Serializable
data class RootCitationDto(
    val surah_number: Int,
    val surah_name: String,
    val surah_name_arabic: String,
    val ayah_number: Int,
    val word_position: Int,
    val word_text: String,
    val verse_text: String,
    val verse_translation_en: String?,
)

@Serializable
data class RootConcordanceResponseDto(
    val root: String,
    val total_occurrences: Int,
    val distinct_lemmas: List<LemmaCountDto>,
    val citations: List<RootCitationDto>,
)

// ---------- Nahw ----------

@Serializable
data class WordPartDto(
    val text: String,
    val kind: String,
    val irab_ar: String,
    val irab_en: String,
    val role_key: String,
    val role_en: String,
    val is_main: Boolean = false,
    val doubt: String? = null,
)

@Serializable
data class WordFactDto(val label: String, val value: String)

@Serializable
data class WordGrammarDto(
    val word_id: Int,
    val surah_number: Int,
    val ayah_number: Int,
    val text_uthmani: String,
    val translation_en: String? = null,
    val has_grammar: Boolean,
    val facts: List<WordFactDto> = emptyList(),
    val parts: List<WordPartDto> = emptyList(),
)

@Serializable
data class NahwTokenDto(
    val position: Int,
    val text_uthmani: String,
    val role_ar: String?,
    val role_en: String,
    val role_key: String,
    val dep_type: String?,
    val irab: String?,
    val head_index: Int?,
    val head_surah_number: Int?,
    val head_ayah_number: Int?,
    val sentence_index: Int?,
    val pos_tag: String? = null,
    val lemma: String? = null,
    val features: String? = null,
    val parts: List<WordPartDto> = emptyList(),
)

@Serializable
data class NahwVerseResponseDto(
    val surah_number: Int,
    val ayah_number: Int,
    val tokens: List<NahwTokenDto>,
    val has_annotations: Boolean = false,
    val message: String? = null,
)

@Serializable
data class NahwParseRequestDto(
    val text: String,
    val is_quranic: Boolean = false,
    val parser: String? = null,
)

@Serializable
data class NahwParseResponseDto(val source: String, val tokens: List<NahwTokenDto>)

@Serializable
data class NahwParserInfoDto(
    val id: String,
    val label: String,
    val available: Boolean,
    val detail: String? = null,
)

@Serializable
data class NahwParsersResponseDto(val parsers: List<NahwParserInfoDto> = emptyList())

@Serializable
data class WordMorphologyDto(
    val text_uthmani: String,
    val text_imlaei: String?,
    val root: String?,
    val lemma: String?,
    val pos_tag: String?,
    val pattern: String?,
    val tense: String?,
    val voice: String?,
    val gender: String?,
    val number: String?,
    val person: String?,
    val features_json: Map<String, JsonElement>?,
)

@Serializable
data class TreebankRelationDto(
    val role: String?,
    val dep_type: String?,
    val head_index: Int?,
    val head_surah_number: Int?,
    val head_ayah_number: Int?,
    val irab: String?,
    val sentence_index: Int?,
)

@Serializable
data class ExplainGroundingDto(
    val word_id: Int,
    val position: Int,
    val surah_number: Int,
    val ayah_number: Int,
    val verse_text: String,
    val translation: String?,
    val morphology: WordMorphologyDto,
    val relation: TreebankRelationDto?,
    val missing_data: List<String> = emptyList(),
)

@Serializable
data class NahwExplainResponseDto(
    val word_id: Int,
    val language: String,
    val source: String,
    val explanation: String,
    val cached: Boolean = false,
    val grounding: ExplainGroundingDto,
)

// ---------- Tutor ----------

@Serializable
data class TutorReferenceDto(
    val surah_number: Int?,
    val ayah_number: Int?,
    val word_id: Int?,
)

@Serializable
data class TutorChatRequestDto(
    val message: String,
    val session_id: Int?,
    val reference: TutorReferenceDto?,
)

@Serializable
data class TutorCitationOutDto(val surah: Int, val ayah: Int)

@Serializable
data class TutorUsageDto(val prompt_tokens: Int?, val completion_tokens: Int?)

@Serializable
data class TutorChatResponseDto(
    val session_id: Int,
    val reply: String,
    val citations: List<TutorCitationOutDto>,
    val model: String,
    val usage: TutorUsageDto,
    val truncated_context: Boolean = false,
    val unresolved_references: List<String> = emptyList(),
    val incomplete: Boolean = false,
)

@Serializable
data class TutorSessionSummaryDto(
    val id: Int,
    val title: String,
    val message_count: Int,
    val created_at: String,
    val updated_at: String,
)

@Serializable
data class TutorSessionListDto(val sessions: List<TutorSessionSummaryDto>)

@Serializable
data class TutorMessageDto(
    val id: Int,
    val role: String,
    val content: String,
    val citations: List<TutorCitationOutDto> = emptyList(),
    val model: String? = null,
    val incomplete: Boolean = false,
    val created_at: String,
)

@Serializable
data class TutorSessionDetailDto(
    val id: Int,
    val title: String,
    val message_count: Int,
    val created_at: String,
    val updated_at: String,
    val messages: List<TutorMessageDto> = emptyList(),
)

// ---------- Health ----------

@Serializable
data class ComponentHealthDto(val status: String, val latency_ms: Double?, val error: String?)

@Serializable
data class HealthResponseDto(
    val status: String,
    val version: String,
    val uptime_seconds: Double,
    val timestamp: String,
    val environment: String,
    val python_version: String,
    val platform: String,
    val database: ComponentHealthDto,
)

@Serializable
data class SimpleProbeResponseDto(val status: String)

// ---------- Learning Path ----------

@Serializable
data class LessonCardDto(
    val id: Int,
    val title: String,
    val module: String,
    val level: String,
    val sequence: Int,
    val root: String? = null,
    val status: String,
    val score: Double? = null,
    val est_minutes: Int,
)

@Serializable
data class PathCountsDto(
    val total: Int,
    val completed: Int,
    val available: Int,
    val locked: Int,
)

@Serializable
data class PathNextItemDto(
    val lesson_id: Int,
    val lesson_title: String,
    val word_id: Int,
    val text_uthmani: String,
    val root: String? = null,
    val kind: String,
)

@Serializable
data class PathPlanResponseDto(
    val level: String,
    val lessons: List<LessonCardDto> = emptyList(),
    val counts: PathCountsDto,
    val next_lesson_id: Int? = null,
    val next_items: List<PathNextItemDto> = emptyList(),
    val levels: List<String> = emptyList(),
)

@Serializable
data class PathProgressCountsDto(
    val total: Int,
    val completed: Int,
    val available: Int,
    val locked: Int,
    val percent: Double,
)

@Serializable
data class ModuleProgressDto(
    val module: String,
    val total: Int,
    val completed: Int,
)

@Serializable
data class RecentQuizDto(
    val attempt_id: Int,
    val lesson_id: Int? = null,
    val score: Int,
    val total: Int,
    val passed: Boolean,
    val completed_at: String? = null,
)

@Serializable
data class PathProgressResponseDto(
    val level: String,
    val counts: PathProgressCountsDto,
    val modules: List<ModuleProgressDto> = emptyList(),
    val xp: Int,
    val streak_days: Int,
    val last_activity_date: String? = null,
    val next_lesson: LessonCardDto? = null,
    val recent_quizzes: List<RecentQuizDto> = emptyList(),
    val words_learned: Int = 0,
    val roots_learned: Int = 0,
    val quiz_scores_over_time: List<RecentQuizDto> = emptyList(),
    val srs: SrsStatsDto,
)

@Serializable
data class LessonListResponseDto(
    val lessons: List<LessonCardDto> = emptyList(),
    val total: Int,
)

@Serializable
data class LessonCompleteResponseDto(
    val lesson_id: Int,
    val status: String,
    val score: Double? = null,
    val unlocked: List<Int> = emptyList(),
    val xp_awarded: Int,
    val streak_days: Int,
    val level: String? = null,
    val level_up: Boolean = false,
    val next_lesson_id: Int? = null,
)

@Serializable
data class LessonDetailResponseDto(
    val id: Int,
    val title: String,
    val module: String,
    val level: String,
    val sequence: Int,
    val root: String? = null,
    val est_minutes: Int,
    val content: JsonObject = JsonObject(emptyMap()),
    val status: String,
)

@Serializable
data class QuizVerseWordDto(
    val word_id: Int? = null,
    val text_uthmani: String? = null,
)

@Serializable
data class QuizVerseDto(
    val surah_number: Int,
    val ayah_number: Int,
    val word_id: Int? = null,
    val translation_en: String? = null,
    val words: List<QuizVerseWordDto> = emptyList(),
)

@Serializable
data class VocabularyWordDto(
    val word_id: Int,
    val text_uthmani: String,
    val gloss: String? = null,
    val description: String? = null,
    val count: Int? = null,
    val examples: List<QuizVerseDto> = emptyList(),
)

@Serializable
data class VocabularyContentDto(
    val root: String? = null,
    val root_letters: String? = null,
    val occurrences: Int? = null,
    val surah_count: Int? = null,
    val percent_of_quran: Double? = null,
    val words: List<VocabularyWordDto> = emptyList(),
    val forms: List<VocabularyWordDto> = emptyList(),
) {
    val taught: List<VocabularyWordDto> get() = words.ifEmpty { forms }
}

@Serializable
data class QuizOptionDto(
    val id: String,
    val text: String,
)

@Serializable
data class QuizQuestionDto(
    val index: Int,
    val type: String,
    val prompt: String,
    val options: List<QuizOptionDto> = emptyList(),
    val word: String? = null,
    val word_id: Int? = null,
    val verse_id: Int? = null,
    val verse_text_uthmani: String? = null,
    val hidden_position: Int? = null,
    val verse: QuizVerseDto? = null,
    val highlight_word_id: Int? = null,
)

@Serializable
data class QuizStartResponseDto(
    val attempt_id: Int,
    val lesson_id: Int,
    val total: Int,
    val questions: List<QuizQuestionDto> = emptyList(),
)

@Serializable
data class QuizAnswerRequestDto(
    val index: Int,
    val option_id: String,
)

@Serializable
data class QuizSubmitRequestDto(
    val answers: List<QuizAnswerRequestDto> = emptyList(),
)

@Serializable
data class QuizResultItemDto(
    val index: Int,
    val question_type: String,
    val chosen_option_id: String? = null,
    val correct_option_id: String,
    val correct: Boolean,
    val explanation: String,
)

@Serializable
data class QuizSubmitResponseDto(
    val attempt_id: Int,
    val lesson_id: Int? = null,
    val score: Int,
    val correct: Int,
    val total: Int,
    val passed: Boolean,
    val xp_awarded: Int,
    val results: List<QuizResultItemDto> = emptyList(),
    val srs_card_ids: List<Int> = emptyList(),
)

@Serializable
data class AdminUserItemDto(
    val id: Int,
    val email: String,
    val name: String,
    val role: String,
    val level: String,
    val is_active: Boolean,
    val xp: Int,
    val streak_days: Int,
    val last_activity_date: String? = null,
    val created_at: String,
)

@Serializable
data class AdminUserListDto(val items: List<AdminUserItemDto> = emptyList(), val total: Int = 0)

@Serializable
data class AdminLessonItemDto(
    val id: Int,
    val title: String,
    val module: String,
    val level: String,
    val sequence: Int,
    val root: String? = null,
    val visible: Boolean = true,
)

@Serializable
data class AdminLessonListDto(val items: List<AdminLessonItemDto> = emptyList(), val total: Int = 0)

@Serializable
data class AdminAuditItemDto(
    val id: Int,
    val admin_id: Int,
    val action: String,
    val target_type: String,
    val target_id: Int? = null,
    val details_json: Map<String, JsonElement>? = null,
    val created_at: String,
)

@Serializable
data class NotificationSettingsDto(
    val id: Int,
    val in_app_enabled: Boolean,
    val email_enabled: Boolean,
    val push_enabled: Boolean,
    val reminder_time: String? = null,
)

@Serializable
data class NotificationDto(
    val id: Int,
    val type: String,
    val title: String,
    val body: String,
    val data_json: Map<String, JsonElement> = emptyMap(),
    val related_id: Int? = null,
    val read_at: String? = null,
    val created_at: String,
)

@Serializable
data class AdminAuditListDto(val items: List<AdminAuditItemDto> = emptyList(), val total: Int = 0)

@Serializable
data class LessonVisibilityRequestDto(val visible: Boolean)

@Serializable
data class RoleOnlyDto(val role: String = "user")

@Serializable
data class NotificationListDto(
    val items: List<NotificationDto> = emptyList(),
    val total: Int,
    val unread_count: Int,
)

@Serializable
data class ProgressDayDto(
    val date: String,
    val label: String,
    val xp: Int,
)

@Serializable
data class ProgressSummaryDto(
    val level: String,
    val xp_total: Int,
    val xp_weekly: Int,
    val streak_days: Int,
    val active_days: Int,
    val badges_earned: Int,
    val badges_total: Int,
    val weekly_xp: List<ProgressDayDto> = emptyList(),
)

@Serializable
data class LeaderboardEntryDto(
    val rank: Int,
    val user_id: Int,
    val name: String,
    val xp: Int,
    val is_current_user: Boolean,
)

@Serializable
data class LeaderboardResponseDto(
    val period: String,
    val week_start: String? = null,
    val entries: List<LeaderboardEntryDto> = emptyList(),
    val current_user: LeaderboardEntryDto? = null,
)

@Serializable
data class DailyChallengeOptionDto(
    val id: String,
    val text: String,
)

@Serializable
data class DailyChallengeResponseDto(
    val challenge_date: String,
    val challenge_key: String,
    val prompt: String,
    val word_id: Int,
    val word_text: String,
    val verse_id: Int,
    val surah_number: Int,
    val ayah_number: Int,
    val verse_text_uthmani: String,
    val options: List<DailyChallengeOptionDto> = emptyList(),
    val completed: Boolean = false,
    val best_score: Int? = null,
)

@Serializable
data class DailyChallengeCompleteRequestDto(
    val challenge_key: String,
    val option_id: String,
)

@Serializable
data class DailyChallengeCompleteResponseDto(
    val challenge_date: String,
    val challenge_key: String,
    val correct: Boolean,
    val score: Int,
    val correct_option_id: String,
    val xp_awarded: Int,
    val already_completed: Boolean,
)


// ---------- Curriculum ----------

@Serializable
data class ConceptCardDto(
    val slug: String,
    val title: String,
    val title_ar: String,
    val strand: String,
    val sequence: Int,
    val summary: String,
    val status: String,
    val mastery: Double,
    val attempts: Int,
    val requires: List<String> = emptyList(),
    val review_status: String,
)

@Serializable
data class ConceptListResponseDto(
    val concepts: List<ConceptCardDto>,
    val mastered: Int,
    val total: Int,
    val next_concept: String? = null,
)

@Serializable
data class RuleSectionDto(val heading: String, val body: String)

@Serializable
data class CurriculumWordDto(val word_id: Int, val text_uthmani: String)

@Serializable
data class CurriculumVerseDto(
    val surah_number: Int,
    val ayah_number: Int,
    val text_uthmani: String,
    val translation_en: String? = null,
    val words: List<CurriculumWordDto>,
)

@Serializable
data class WorkedExampleDto(
    val word_id: Int,
    val word_text: String,
    val note: String,
    val verse: CurriculumVerseDto,
)

@Serializable
data class ConceptDetailResponseDto(
    val slug: String,
    val title: String,
    val title_ar: String,
    val strand: String,
    val summary: String,
    val status: String,
    val mastery: Double,
    val attempts: Int,
    val review_status: String,
    val rule: List<RuleSectionDto>,
    val worked_examples: List<WorkedExampleDto>,
)

@Serializable
data class ExerciseOptionDto(val id: String, val text: String)

@Serializable
data class ExerciseItemDto(
    val id: Int,
    val prompt: String,
    val highlight_word_id: Int? = null,
    val verse: CurriculumVerseDto,
    val options: List<ExerciseOptionDto>,
)

@Serializable
data class PracticeResponseDto(val concept: String, val exercises: List<ExerciseItemDto>)

@Serializable
data class ExerciseAnswerRequestDto(val option_id: String)

@Serializable
data class ExerciseAnswerResponseDto(
    val exercise_id: Int,
    val correct: Boolean,
    val correct_option_id: String,
    val explanation: String,
    val mastery: Double,
    val attempts: Int,
    val mastered: Boolean,
    val xp_awarded: Int,
    val unlocked: List<String> = emptyList(),
)

@Serializable
data class SurahGoalResponseDto(
    val surah_number: Int,
    val name_arabic: String,
    val name_transliteration: String,
    val verses: List<CurriculumVerseDto>,
    val concepts: List<ConceptCardDto>,
    val mastered: Int,
    val total: Int,
    val next_concept: String? = null,
)

@Serializable
data class PlacementTestDto(val total: Int, val questions: List<QuizQuestionDto> = emptyList())

@Serializable
data class PlacementSkillDto(val type: String, val correct: Int, val total: Int)

@Serializable
data class PlacementResultDto(
    val correct: Int,
    val total: Int,
    val placed_level: String,
    val previous_level: String,
    val skills: List<PlacementSkillDto> = emptyList(),
    val results: List<QuizResultItemDto> = emptyList(),
)

@Serializable
data class DeleteAccountRequestDto(val password: String)

@Serializable
data class ForgotPasswordRequestDto(val email: String)

@Serializable
data class ResetPasswordRequestDto(val email: String, val code: String, val new_password: String)
