package com.tvguard.agent;

import org.junit.Test;
import static org.junit.Assert.*;

public class PairingFeedbackTest {
    @Test public void forbiddenDoesNotClaimTheWindowWasClosed() {
        String note = PairingFeedback.httpError(403);
        assertTrue(note.contains("403") && note.contains("窗口") && note.contains("绑定"));
        assertFalse(note.contains("未开放"));
    }
    @Test public void missingReceiverAndServerErrorHaveDistinctGuidance() {
        assertTrue(PairingFeedback.httpError(404).contains("未找到配对接口"));
        assertTrue(PairingFeedback.httpError(503).contains("服务异常（HTTP 503）"));
        assertEquals("接收端未接受配对请求（HTTP 302）", PairingFeedback.httpError(302));
    }
}
