"""YOLO Poseによる人物トラッキングとプレイヤー割り当て管理。"""

import threading
import time

import torch
from ultralytics import YOLO

from . import config


class Player:
    """1人のプレイヤーの状態（Track ID・最終位置・手首座標）を保持する。"""

    def __init__(self, player_id, track_id, position):
        self.player_id = player_id          # 1 or 2
        self.track_id = track_id
        self.last_pos = position            # 人物中心 (x, y)
        self.last_seen = time.time()
        self.wrists = []                    # 今フレームの有効な手首座標 [(x, y), ...]

    def update(self, track_id, position, wrists):
        self.track_id = track_id
        self.last_pos = position
        self.last_seen = time.time()
        self.wrists = wrists


class PlayerTracker:
    """YOLO Pose追跡結果をPlayer1/Player2に対応付ける。

    - 初期登録: 左側の人物 → Player1、右側 → Player2
    - IDロスト時: 未知のTrack IDを最終位置が最も近いプレイヤーへ再割当て
    - フォールバック: 画面左半分 → Player1、右半分 → Player2
    """

    def __init__(self, model_path=config.MODEL_PATH):
        self.model = YOLO(model_path)
        self.players = {}  # player_id -> Player
        # 利用可能ならGPU(MPS)へ推論を逃がし、描画側のCPUコアを圧迫しない
        self.device = "mps" if torch.backends.mps.is_available() else "cpu"

        # --- 非同期推論用 ---
        # YOLO推論(数十ms)を描画ループと切り離すため専用スレッドで実行する。
        # 描画側は常に「直近で得られた検出結果」を即座に読み取るだけなので、
        # 推論が多少遅くても画面のカクつきには繋がらない。
        self._lock = threading.Lock()
        self._pending_frame = None
        self._latest_detections = []
        self._stop = False
        self._thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._thread.start()

    @property
    def registered(self):
        return len(self.players) == 2

    def reset(self):
        self.players = {}

    def submit_frame(self, frame):
        """推論対象フレームを差し替える。処理が追いつかない場合は古いフレームを捨てる。"""
        with self._lock:
            self._pending_frame = frame

    def get_latest_detections(self):
        """直近の推論スレッドが完了した検出結果を返す(ノンブロッキング)。"""
        with self._lock:
            return self._latest_detections

    def close(self):
        self._stop = True
        self._thread.join(timeout=1.0)

    def _worker_loop(self):
        while not self._stop:
            with self._lock:
                frame = self._pending_frame
                self._pending_frame = None
            if frame is None:
                time.sleep(0.001)
                continue
            detections = self._detect(frame)
            with self._lock:
                self._latest_detections = detections

    def _detect(self, frame):
        """フレームに対して追跡付き推論を行い、検出リストを返す。

        戻り値: [{"track_id": int, "center": (x, y), "wrists": [(x, y), ...]}, ...]
        """
        results = self.model.track(
            frame,
            persist=True,
            imgsz=config.INFERENCE_IMGSZ,
            conf=config.DETECTION_CONF_THRESHOLD,
            device=self.device,
            verbose=False,
        )
        r = results[0]
        if r.boxes is None or r.boxes.id is None or r.keypoints is None:
            return []

        ids = r.boxes.id.int().cpu().tolist()
        boxes = r.boxes.xyxy.cpu().numpy()
        kpts = r.keypoints.data.cpu().numpy()  # (n, 17, 3) -> x, y, conf

        detections = []
        for i, track_id in enumerate(ids):
            x1, y1, x2, y2 = boxes[i]
            center = ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
            wrists = []
            for kp_idx in (config.LEFT_WRIST, config.RIGHT_WRIST):
                x, y, conf = kpts[i, kp_idx]
                if conf > config.KEYPOINT_CONF_THRESHOLD:
                    wrists.append((float(x), float(y)))
            detections.append(
                {"track_id": int(track_id), "center": center, "wrists": wrists}
            )
        return detections

    def try_register(self, detections):
        """2人以上検出されたら左右位置でプレイヤーを登録する。成功時True。"""
        if len(detections) < 2:
            return False
        ordered = sorted(detections, key=lambda d: d["center"][0])
        left, right = ordered[0], ordered[-1]
        self.players = {
            1: Player(1, left["track_id"], left["center"]),
            2: Player(2, right["track_id"], right["center"]),
        }
        return True

    def update(self, detections, frame_width):
        """検出結果を登録済みプレイヤーへ対応付ける。"""
        if not self.registered:
            return

        for player in self.players.values():
            player.wrists = []

        known_ids = {p.track_id: p for p in self.players.values()}
        unmatched = []
        updated = set()

        # 1) Track ID一致で対応付け
        for det in detections:
            player = known_ids.get(det["track_id"])
            if player is not None and player.player_id not in updated:
                player.update(det["track_id"], det["center"], det["wrists"])
                updated.add(player.player_id)
            else:
                unmatched.append(det)

        # 2) 未知のIDは最終位置が近いプレイヤーへ再割当て
        for det in unmatched:
            candidates = [
                p for p in self.players.values() if p.player_id not in updated
            ]
            if not candidates:
                break  # 3人目以降は無視
            cx, cy = det["center"]
            nearest = min(
                candidates,
                key=lambda p: (p.last_pos[0] - cx) ** 2 + (p.last_pos[1] - cy) ** 2,
            )
            # フォールバック: 距離が大きすぎる場合は画面の左右で判定
            dist = (
                (nearest.last_pos[0] - cx) ** 2 + (nearest.last_pos[1] - cy) ** 2
            ) ** 0.5
            if dist > frame_width / 2:
                side_id = 1 if cx < frame_width / 2 else 2
                if side_id not in updated:
                    nearest = self.players[side_id]
                else:
                    continue
            nearest.update(det["track_id"], det["center"], det["wrists"])
            updated.add(nearest.player_id)
