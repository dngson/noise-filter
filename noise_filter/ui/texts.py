"""Every Vietnamese string the UI shows."""
from noise_filter import __version__
from noise_filter.engine.engine import EngineStatus

APP_NAME = "Lọc tiếng ồn"
APP_TITLE = f"{APP_NAME} {__version__}"

STATUS_TEXT = {
    EngineStatus.FILTERING: "Đang lọc",
    EngineStatus.BYPASS: "Đã tắt lọc",
    EngineStatus.DEGRADED: "Lỗi bộ lọc – đang cho tiếng đi thẳng",
    EngineStatus.NO_CABLE: "Chưa cài VB-Cable",
    EngineStatus.NO_MIC: "Không tìm thấy mic",
    EngineStatus.STOPPED: "Đã dừng",
}

# Tray icon colours (RGB)
STATUS_COLOUR = {
    EngineStatus.FILTERING: (46, 160, 67),    # green
    EngineStatus.BYPASS: (140, 140, 140),     # grey
    EngineStatus.DEGRADED: (230, 140, 20),    # orange
    EngineStatus.NO_CABLE: (210, 40, 40),     # red
    EngineStatus.NO_MIC: (210, 40, 40),       # red
    EngineStatus.STOPPED: (140, 140, 140),    # grey
}

CABLE_GUIDE = ("Chưa có mic ảo VB-Cable. Tải và cài từ trang chính thức, "
               "khởi động lại máy, rồi mở lại app.")
CABLE_LINK = "Mở trang tải VB-Cable"
MONITOR_SPEAKER_WARNING = "Bạn đang dùng loa – Nghe thử sẽ gây hú. Hãy cắm tai nghe."
MONITOR_DEVICE_CHANGED = "Thiết bị nghe đã đổi nên Nghe thử đã tự tắt. Cắm tai nghe rồi bật lại."
SPEAKER_IS_CABLE_WARNING = ("Bạn sẽ không nghe thấy gì: Windows đang phát âm thanh vào cáp ảo CABLE. "
                            "Hãy chọn Output là loa hoặc tai nghe.")
SOUND_SETTINGS_LINK = "Mở cài đặt âm thanh"
CALL_APP_HINT = "Trong Meet, Zoom, Zalo…, chọn mic"
CABLE_OUTPUT_NAME = "CABLE Output"

MENU_ENABLE = "Bật lọc"
MENU_DISABLE = "Tắt lọc"
MENU_SETTINGS = "Cài đặt…"
MENU_QUIT = "Thoát"
MENU_RETRY = "Thử lại"

SECTION_MIC = "Micro"
SECTION_FILTER = "Lọc tiếng ồn"
SECTION_ECHO = "Khử tiếng vọng"
SECTION_MONITOR = "Nghe thử"
SECTION_CALL = "Dùng trong cuộc gọi"

LABEL_MIC = "Mic của bạn"
LABEL_FILTER = "Bật lọc tiếng ồn"
LABEL_ATTEN = "Mức lọc"
LABEL_ATTEN_LOW = "Nhẹ – giữ giọng tự nhiên"
LABEL_ATTEN_HIGH = "Mạnh – cắt nhiều ồn"
LABEL_ECHO = "Khử tiếng vọng"
ECHO_HINT = "Dùng khi bật loa ngoài."
ECHO_WARNING = "Không nghe được tiếng loa nên chưa khử vọng được. Hãy đeo tai nghe."
LABEL_MONITOR = "Nghe thử"
MONITOR_HINT = "Nghe lại giọng mình sau khi lọc. Cần tai nghe."
LABEL_LEVEL_IN = "Tiếng vào"
LABEL_LEVEL_OUT = "Sau khi lọc"
LABEL_AUTOSTART = "Khởi động cùng Windows"
LABEL_STATUS = "Trạng thái"
LABEL_NO_MIC_ITEM = "(không có mic)"
