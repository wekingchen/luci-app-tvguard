package com.tvguard.agent;

/** User-facing interpretation only; never expose a response body or pairing key. */
final class PairingFeedback {
    private PairingFeedback() { }

    static String httpError(int status) {
        if (status == 403)
            return "配对被拒（HTTP 403）：请重新开启 120 秒窗口，确认绑定的是这台电视";
        if (status == 404)
            return "未找到配对接口（HTTP 404），请检查路由器地址和 TVGuard 安装";
        if (status >= 500 && status <= 599)
            return "接收端服务异常（HTTP " + status + "），请检查路由器上的 TVGuard";
        return "接收端未接受配对请求（HTTP " + status + "）";
    }
}
