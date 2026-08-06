"""複数人対戦ペイントバトルゲーム エントリポイント。

カメラの前で手を動かして画面を塗り合い、制限時間終了時に
塗った面積が広いプレイヤーが勝利する。
"""

import argparse
import sys
import time
from enum import Enum, auto

import cv2
import pygame

from game import camera, config
from game.paint_canvas import PaintCanvas
from game.player_tracker import PlayerTracker
from game.ui import UI


class GameState(Enum):
    WAITING = auto()
    CONFIRMING = auto()
    COUNTDOWN = auto()
    PLAYING = auto()
    RESULT = auto()


def parse_args():
    parser = argparse.ArgumentParser(description="camera paint battle")
    parser.add_argument(
        "--camera",
        type=int,
        default=None,
        help="camera device index (skips the camera selection screen)",
    )
    parser.add_argument("--duration", type=int, default=config.GAME_DURATION, choices=[30, 60, 90], help="game duration in seconds")
    parser.add_argument("--players", type=int, default=config.DEFAULT_PLAYER_COUNT, choices=config.SUPPORTED_PLAYER_COUNTS, help="number of players")
    parser.add_argument("--model", type=str, default=config.MODEL_PATH, help="YOLO pose model path")
    parser.add_argument("--fullscreen", action="store_true", help="run in fullscreen mode")
    return parser.parse_args()


def setup_camera(screen, ui, clock, camera_index):
    """使用するカメラを決定して開く。中断された場合は None を返す。

    --camera が明示されていればその値をそのまま使い、指定がなければ
    接続カメラを検索して選択画面を表示する (候補が1つだけなら省略)。
    """
    if camera_index is not None:
        return camera.open_camera(camera_index)

    ui.draw_message(ui.t("camera_scan"))
    pygame.display.flip()
    indices = camera.list_cameras()
    if not indices:
        raise RuntimeError("利用可能なカメラが見つかりませんでした")
    if len(indices) == 1:
        return camera.open_camera(indices[0])

    _, cap = camera.select_camera(screen, ui, clock, indices, initial_index=config.CAMERA_INDEX)
    return cap


def main():
    args = parse_args()

    pygame.init()
    if args.fullscreen:
        screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    else:
        screen = pygame.display.set_mode((config.WINDOW_WIDTH, config.WINDOW_HEIGHT))
    pygame.display.set_caption("Paint Battle")
    clock = pygame.time.Clock()
    ui = UI(screen)

    cap = setup_camera(screen, ui, clock, args.camera)
    if cap is None:  # カメラ選択画面で中断された
        pygame.quit()
        return

    tracker = PlayerTracker(args.model, args.players)
    canvas = None  # 最初のフレーム取得後に実解像度で生成

    state = GameState.WAITING
    state_since = time.time()
    coverages = {player_id: 0.0 for player_id in range(1, args.players + 1)}

    def change_state(new_state):
        nonlocal state, state_since
        state = new_state
        state_since = time.time()

    running = True
    while running:
        # --- 入力処理 ---
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif event.key == pygame.K_r and state == GameState.RESULT:
                    canvas.reset()
                    tracker.reset()
                    coverages = {player_id: 0.0 for player_id in range(1, args.players + 1)}
                    change_state(GameState.WAITING)

        # --- カメラ取得 (鏡像化して自然な操作感にする) ---
        ok, frame = cap.read()
        if not ok:
            continue
        frame = cv2.flip(frame, 1)
        frame_h, frame_w = frame.shape[:2]
        if canvas is None:
            canvas = PaintCanvas(frame_w, frame_h, args.players)

        # --- 推論・トラッキング (鏡像フレームに対して行うため座標も鏡像) ---
        # 推論はバックグラウンドスレッドで非同期に実行されるため、ここでは
        # 最新フレームを渡し、直近の検出結果を即座に取得するだけ(ノンブロッキング)。
        tracker.submit_frame(frame)
        detections = tracker.get_latest_detections()
        elapsed = time.time() - state_since

        # --- 状態ごとの更新 ---
        if state == GameState.WAITING:
            if tracker.try_register(detections):
                change_state(GameState.CONFIRMING)
                elapsed = 0.0

        elif state == GameState.CONFIRMING:
            visible_player_ids = tracker.update(detections, frame_w)
            if len(visible_player_ids) < args.players:
                tracker.reset()
                change_state(GameState.WAITING)
                elapsed = 0.0
            elif elapsed >= config.REGISTRATION_CONFIRM_SECONDS:
                change_state(GameState.COUNTDOWN)
                elapsed = 0.0

        elif state == GameState.COUNTDOWN:
            tracker.update(detections, frame_w)
            if elapsed >= config.COUNTDOWN_SECONDS + 0.8:  # "GO!" 表示分を含む
                change_state(GameState.PLAYING)

        elif state == GameState.PLAYING:
            tracker.update(detections, frame_w)
            for player in tracker.players.values():
                for wx, wy in player.wrists:
                    canvas.stamp(wx, wy, player.player_id)
            coverages = canvas.coverage()
            if elapsed >= args.duration:
                coverages = canvas.coverage()
                change_state(GameState.RESULT)

        elif state == GameState.RESULT:
            tracker.update(detections, frame_w)

        # --- 映像合成 ---
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        if state in (GameState.PLAYING, GameState.RESULT) and canvas is not None:
            rgb = canvas.compose(rgb)

        # ブラシ位置マーカー
        if state == GameState.CONFIRMING:
            for player in tracker.players.values():
                color = config.PLAYER_COLORS[player.player_id]
                cx, cy = int(player.last_pos[0]), int(player.last_pos[1])
                radius = max(60, int(frame_w * 0.055))
                cv2.circle(rgb, (cx, cy), radius, color, 5)
                cv2.line(rgb, (cx - radius - 18, cy), (cx - radius + 18, cy), color, 4)
                cv2.line(rgb, (cx + radius - 18, cy), (cx + radius + 18, cy), color, 4)
                cv2.line(rgb, (cx, cy - radius - 18), (cx, cy - radius + 18), color, 4)
                cv2.line(rgb, (cx, cy + radius - 18), (cx, cy + radius + 18), color, 4)
                cv2.putText(
                    rgb,
                    f"P{player.player_id}",
                    (cx - 28, cy - radius - 22),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1.2,
                    color,
                    3,
                    cv2.LINE_AA,
                )

        if state in (GameState.COUNTDOWN, GameState.PLAYING):
            for player in tracker.players.values():
                color = config.PLAYER_COLORS[player.player_id]
                for wx, wy in player.wrists:
                    cv2.circle(rgb, (int(wx), int(wy)), config.BRUSH_RADIUS, color, 4)

        # --- pygameへ転送・スケーリング ---
        surface = pygame.image.frombuffer(rgb.tobytes(), (frame_w, frame_h), "RGB")
        if surface.get_size() != screen.get_size():
            surface = pygame.transform.scale(surface, screen.get_size())
        screen.blit(surface, (0, 0))

        # --- UI描画 ---
        if state == GameState.WAITING:
            ui.draw_waiting(len(detections), args.players)
        elif state == GameState.CONFIRMING:
            remaining = config.REGISTRATION_CONFIRM_SECONDS - elapsed
            ui.draw_registration_confirm(remaining)
        elif state == GameState.COUNTDOWN:
            ui.draw_countdown(config.COUNTDOWN_SECONDS - elapsed)
        elif state == GameState.PLAYING:
            ui.draw_hud(args.duration - elapsed, coverages)
        elif state == GameState.RESULT:
            ui.draw_result(coverages)

        pygame.display.flip()
        clock.tick(config.TARGET_FPS)

    tracker.close()
    cap.release()
    pygame.quit()


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(f"エラー: {e}", file=sys.stderr)
        sys.exit(1)
