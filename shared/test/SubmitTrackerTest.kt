package com.meher.jawhar.data

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class SubmitTrackerTest {
    @Test
    fun requestSurvivesLoadingReset() {
        val tracker = SubmitTracker()
        tracker.submit()
        val requestId = tracker.requestId
        tracker.finish()
        assertEquals(requestId, tracker.requestId)
        assertEquals(1, requestId)
    }

    @Test
    fun eachSubmitCreatesANewRequest() {
        val tracker = SubmitTracker()
        tracker.submit()
        val first = tracker.requestId
        tracker.finish()
        tracker.submit()
        assertTrue(tracker.requestId > first)
    }
}
