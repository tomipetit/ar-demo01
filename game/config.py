"""ゲーム全体で使用する定数定義。"""

# --- カメラ設定 ---
CAMERA_INDEX = 0
CAMERA_SCAN_MAX = 6           # 起動時に接続カメラを探す際に試すデバイスインデックスの上限 (0..この値-1)
CAMERA_WIDTH = 1280
CAMERA_HEIGHT = 720
CAMERA_FPS = 30

# --- 画面設定 ---
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
TARGET_FPS = 30

# --- YOLO設定 ---
MODEL_PATH = "yolo11n-pose.pt"
INFERENCE_IMGSZ = 320        # YOLO入力解像度 (既定640)。小さいほど高速
KEYPOINT_CONF_THRESHOLD = 0.5
DETECTION_CONF_THRESHOLD = 0.3
# COCOキーポイントの手首インデックス
LEFT_WRIST = 9
RIGHT_WRIST = 10

# --- プレイヤー設定 (色はRGB) ---
P1_COLOR = (40, 110, 255)    # 青
P2_COLOR = (255, 140, 0)     # オレンジ
P3_COLOR = (40, 210, 120)    # 緑
PLAYER_COLORS = {1: P1_COLOR, 2: P2_COLOR, 3: P3_COLOR}
DEFAULT_PLAYER_COUNT = 2
SUPPORTED_PLAYER_COUNTS = (2, 3)

# --- 描画設定 ---
BRUSH_RADIUS = 50            # 円形ブラシ半径 (px)
PAINT_ALPHA = 0.55           # ペイントオーバーレイの不透明度

# --- ゲーム設定 ---
GAME_DURATION = 30           # 制限時間 (秒)。30 / 60 / 90 に変更可能
REGISTRATION_CONFIRM_SECONDS = 5  # 人物特定後、指定人数が映り続けているか確認する秒数
COUNTDOWN_SECONDS = 3        # 開始前カウントダウン
HIDE_COVERAGE_LAST_SECONDS = 10   # 残りこの秒数以内は上部の割合表示を隠す (終盤の緊張感を演出)
