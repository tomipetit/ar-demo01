"""塗装マップの管理・ブラシ描画・面積集計・オーバーレイ合成。"""

import cv2
import numpy as np

from . import config


class PaintCanvas:
    """カメラ解像度の塗装マップ (0=未塗装, 1以降=Player) を管理する。"""

    def __init__(self, width, height, player_count=config.DEFAULT_PLAYER_COUNT, brush_radius=config.BRUSH_RADIUS):
        self.width = width
        self.height = height
        self.player_count = player_count
        self.paint_map = np.zeros((height, width), dtype=np.uint8)

        # 円形ブラシのブールマスクを事前計算
        r = brush_radius
        self.radius = r
        yy, xx = np.ogrid[-r : r + 1, -r : r + 1]
        self._disk = (xx * xx + yy * yy) <= r * r

        # 塗装マップ -> RGB色のルックアップテーブル
        self._lut = np.zeros((player_count + 1, 3), dtype=np.uint8)
        for player_id in range(1, player_count + 1):
            self._lut[player_id] = config.PLAYER_COLORS[player_id]

    def reset(self):
        self.paint_map[:] = 0

    def stamp(self, x, y, value):
        """(x, y) を中心に円形ブラシで塗る。後塗り上書き。"""
        x, y, r = int(round(x)), int(round(y)), self.radius
        x0, x1 = max(x - r, 0), min(x + r + 1, self.width)
        y0, y1 = max(y - r, 0), min(y + r + 1, self.height)
        if x0 >= x1 or y0 >= y1:
            return
        # ブラシマスクを画面内に収まる範囲へクリップ
        mx0, mx1 = x0 - (x - r), x1 - (x - r)
        my0, my1 = y0 - (y - r), y1 - (y - r)
        region = self.paint_map[y0:y1, x0:x1]
        region[self._disk[my0:my1, mx0:mx1]] = value

    def coverage(self):
        """各Playerの塗り割合を {player_id: 0.0〜1.0} で返す。"""
        counts = np.bincount(self.paint_map.ravel(), minlength=self.player_count + 1)
        total = float(self.paint_map.size)
        return {
            player_id: counts[player_id] / total
            for player_id in range(1, self.player_count + 1)
        }

    def compose(self, frame_rgb):
        """カメラ映像(RGB)にペイントを半透明合成した画像を返す。"""
        mask = self.paint_map > 0
        if not mask.any():
            return frame_rgb
        overlay = self._lut[self.paint_map]
        alpha = config.PAINT_ALPHA
        blended = cv2.addWeighted(frame_rgb, 1.0 - alpha, overlay, alpha, 0.0)
        out = frame_rgb.copy()
        out[mask] = blended[mask]
        return out
