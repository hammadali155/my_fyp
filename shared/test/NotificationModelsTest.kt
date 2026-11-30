package com.meher.jawhar.data.api

import kotlinx.serialization.json.Json
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class NotificationModelsTest {
    private val json = Json { ignoreUnknownKeys = true; isLenient = true }

    @Test
    fun parsesNotificationSettingsWithInAppOnlyDefaults() {
        val raw = """{"id":1,"in_app_enabled":true,"email_enabled":false,"push_enabled":false,"reminder_time":"20:00"}"""
        val dto = json.decodeFromString<NotificationSettingsDto>(raw)
        assertEquals(true, dto.in_app_enabled)
        assertEquals(false, dto.email_enabled)
        assertEquals(false, dto.push_enabled)
        assertEquals("20:00", dto.reminder_time)
    }

    @Test
    fun parsesNotificationListWithUnreadCount() {
        val raw = """{"items":[{"id":7,"type":"badge_earned","title":"Badge unlocked","body":"You earned the First Review badge.","data_json":{"badge_slug":"first_review"},"related_id":1,"read_at":null,"created_at":"2026-11-30T12:00:00"}],"total":1,"unread_count":1}"""
        val dto = apiJson.decodeFromString<NotificationListDto>(raw)
        assertEquals(1, dto.total)
        assertEquals(1, dto.unread_count)
        assertEquals("badge_earned", dto.items[0].type)
        assertEquals("first_review", dto.items[0].data_json["badge_slug"].toString().trim('"'))
        assertEquals(null, dto.items[0].read_at)
    }

    @Test
    fun settingsPatchSendsExplicitNullReminderTime() {
        val body = notificationSettingsPatch(reminderTime = null, includeReminderTime = true)
        assertEquals("null", body["reminder_time"]?.toString())
        assertEquals(null, body["in_app_enabled"])
    }

    @Test
    fun settingsPatchOmitsUnchangedFields() {
        val body = notificationSettingsPatch(inAppEnabled = false)
        assertEquals("false", body["in_app_enabled"]?.toString())
        assertTrue(body.keys.size == 1)
    }
}
