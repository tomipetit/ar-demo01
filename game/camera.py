"""カメラデバイスの列挙・オープンと、起動時のカメラ選択画面。"""

import cv2
import pygame

from . import config


def open_camera(index):
    """指定インデックスのカメラを開き、希望する解像度・FPSを設定する。"""
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        cap.release()
        raise RuntimeError(f"カメラ (index={index}) を開けませんでした")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, config.CAMERA_FPS)
    return cap


def list_cameras(max_index=config.CAMERA_SCAN_MAX):
    """0..max_index-1 を順に開き、実際にフレームを取得できたインデックスを返す。

    OpenCV には接続デバイスを列挙するAPIがないため、総当たりで開いて確認する。
    存在しないインデックスに対してバックエンドの警告が出力される場合があるが動作に影響はない。
    """
    available = []
    for index in range(max_index):
        cap = cv2.VideoCapture(index)
        if cap.isOpened():
            ok, _ = cap.read()
            if ok:
                available.append(index)
        cap.release()
    return available


def select_camera(screen, ui, clock, indices, initial_index=None):
    """カメラ選択画面を表示し、(選択したインデックス, 開いたVideoCapture) を返す。

    ←→ で切り替え、Enter で決定。中断された場合は (None, None) を返す。
    決定されたカメラはそのまま本編で使うため、開いたまま返す。
    """
    if not indices:
        raise RuntimeError("利用可能なカメラが見つかりませんでした")

    cursor = indices.index(initial_index) if initial_index in indices else 0
    cap = open_camera(indices[cursor])

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                cap.release()
                return None, None
            if event.type != pygame.KEYDOWN:
                continue
            if event.key in (pygame.K_ESCAPE, pygame.K_q):
                cap.release()
                return None, None
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return indices[cursor], cap
            if event.key in (pygame.K_RIGHT, pygame.K_DOWN, pygame.K_TAB):
                delta = 1
            elif event.key in (pygame.K_LEFT, pygame.K_UP):
                delta = -1
            else:
                continue
            if len(indices) > 1:
                cursor = (cursor + delta) % len(indices)
                cap.release()
                cap = open_camera(indices[cursor])

        # --- プレビュー取得 (本編と同じく鏡像表示) ---
        ok, frame = cap.read()
        preview = None
        if ok:
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame_h, frame_w = rgb.shape[:2]
            preview = pygame.image.frombuffer(rgb.tobytes(), (frame_w, frame_h), "RGB")

        ui.draw_camera_select(preview, indices[cursor], cursor + 1, len(indices))
        pygame.display.flip()
        clock.tick(config.TARGET_FPS)
