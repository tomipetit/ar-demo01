"""塗装マップの管理・ブラシ描画・面積集計・オーバーレイ合成。"""

import cv2
import numpy as np

from . import config


class PaintCanvas:
    """カメラ解像度の塗装マップ (0=未塗装, 1=Player1, 2=Player2) を管理する。"""

    def __init__(self, width, height, brush_radius=config.BRUSH_RADIUS):
        self.width = width
        self.height = height
        self.paint_map = np.zeros((height, width), dtype=np.uint8)

        # 円形ブラシのブールマスクを事前計算
        r = brush_radius
        self.radius = r
        yy, xx = np.ogrid[-r : r + 1, -r : r + 1]
        self._disk = (xx * xx + yy * yy) <= r * r

        # 塗装マップ -> RGB色のルックアップテーブル
        self._lut = np.zeros((3, 3), dtype=np.uint8)
        self._lut[1] = config.P1_COLOR
        self._lut[2] = config.P2_COLOR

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
        """(Player1割合, Player2割合) を0.0〜1.0で返す。"""
        counts = np.bincount(self.paint_map.ravel(), minlength=3)
        total = float(self.paint_map.size)
        return counts[1] / total, counts[2] / total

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
