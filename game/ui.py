"""Pygameによる画面描画（HUD・カウントダウン・登録画面・結果画面）。"""

import math
import time

import pygame

from . import config

# 日本語表示可能なフォント候補 (macOS / Windows)
JP_FONT_CANDIDATES = [
    "hiraginosansgb",
    "hiraginokakugothicpron",
    "hiraginosans",
    "yugothicui",
    "yugothic",
    "meiryo",
    "msgothic",
    "notosanscjkjp",
]

TEXT = {
    "waiting_title": {"jp": "2人がカメラの前に立ってください", "en": "Two players, stand in front of the camera"},
    "waiting_sub": {"jp": "左側 → Player1（青）  右側 → Player2（オレンジ）", "en": "Left -> Player1 (Blue)   Right -> Player2 (Orange)"},
    "detected": {"jp": "検出中: {n}人", "en": "Detected: {n}"},
    "go": {"jp": "スタート!", "en": "GO!"},
    "time": {"jp": "残り {s} 秒", "en": "TIME {s}s"},
    "winner": {"jp": "WINNER", "en": "WINNER"},
    "draw": {"jp": "引き分け!", "en": "DRAW!"},
    "player": {"jp": "Player{n}", "en": "Player{n}"},
    "restart": {"jp": "R: もう一度  /  ESC: 終了", "en": "R: Restart  /  ESC: Quit"},
}


def _find_jp_font():
    for name in JP_FONT_CANDIDATES:
        path = pygame.font.match_font(name)
        if path:
            return name
    return None


class UI:
    """テキスト・HUD描画を担当する。日本語フォントがなければ英語表記に切替。"""

    def __init__(self, screen):
        self.screen = screen
        jp_font = _find_jp_font()
        self.lang = "jp" if jp_font else "en"
        self.font_small = pygame.font.SysFont(jp_font, 28)
        self.font_medium = pygame.font.SysFont(jp_font, 48)
        self.font_large = pygame.font.SysFont(jp_font, 96)
        self.font_huge = pygame.font.SysFont(jp_font, 200)

    def t(self, key, **kwargs):
        return TEXT[key][self.lang].format(**kwargs)

    def _blit_center(self, surf, cx, cy):
        rect = surf.get_rect(center=(cx, cy))
        self.screen.blit(surf, rect)

    def _text_with_shadow(self, font, text, color, cx, cy):
        shadow = font.render(text, True, (0, 0, 0))
        self._blit_center(shadow, cx + 3, cy + 3)
        self._blit_center(font.render(text, True, color), cx, cy)

    # ---------- 待機画面 ----------
    def draw_waiting(self, num_detected):
        w, h = self.screen.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        self.screen.blit(dim, (0, 0))
        self._text_with_shadow(self.font_medium, self.t("waiting_title"), (255, 255, 255), w // 2, h // 2 - 60)
        self._text_with_shadow(self.font_small, self.t("waiting_sub"), (220, 220, 220), w // 2, h // 2 + 10)
        self._text_with_shadow(self.font_small, self.t("detected", n=num_detected), (220, 220, 220), w // 2, h // 2 + 60)

    # ---------- カウントダウン ----------
    def draw_countdown(self, remaining):
        w, h = self.screen.get_size()
        if remaining > 0:
            text = str(int(math.ceil(remaining)))
        else:
            text = self.t("go")
        self._text_with_shadow(self.font_huge, text, (255, 255, 90), w // 2, h // 2)

    # ---------- プレイ中HUD ----------
    def draw_hud(self, remaining_sec, p1_ratio, p2_ratio):
        w, _ = self.screen.get_size()

        # 残り時間 (中央上部)
        color = (255, 80, 80) if remaining_sec <= 5 else (255, 255, 255)
        self._text_with_shadow(self.font_medium, self.t("time", s=int(math.ceil(remaining_sec))), color, w // 2, 40)

        # 各プレイヤーの塗り割合
        p1_text = f"P1 {p1_ratio * 100:.1f}%"
        p2_text = f"P2 {p2_ratio * 100:.1f}%"
        self._text_with_shadow(self.font_medium, p1_text, config.P1_COLOR, 160, 40)
        self._text_with_shadow(self.font_medium, p2_text, config.P2_COLOR, w - 160, 40)

        # 塗り合い状況バー
        bar_w, bar_h, y = w // 2, 18, 84
        x0 = (w - bar_w) // 2
        painted = p1_ratio + p2_ratio
        pygame.draw.rect(self.screen, (60, 60, 60), (x0, y, bar_w, bar_h), border_radius=6)
        if painted > 0:
            p1_w = int(bar_w * p1_ratio)
            p2_w = int(bar_w * p2_ratio)
            if p1_w > 0:
                pygame.draw.rect(self.screen, config.P1_COLOR, (x0, y, p1_w, bar_h), border_radius=6)
            if p2_w > 0:
                pygame.draw.rect(self.screen, config.P2_COLOR, (x0 + bar_w - p2_w, y, p2_w, bar_h), border_radius=6)

    # ---------- 結果画面 ----------
    def draw_result(self, p1_ratio, p2_ratio):
        w, h = self.screen.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        self.screen.blit(dim, (0, 0))

        if p1_ratio > p2_ratio:
            winner = 1
        elif p2_ratio > p1_ratio:
            winner = 2
        else:
            winner = 0

        # 勝利演出: パルスする勝者テキストと勝者色の枠
        pulse = 1.0 + 0.06 * math.sin(time.time() * 6.0)
        if winner:
            win_color = config.PLAYER_COLORS[winner]
            pygame.draw.rect(self.screen, win_color, (0, 0, w, h), width=int(12 * pulse) + 4)
            self._text_with_shadow(self.font_large, self.t("winner"), (255, 255, 120), w // 2, h // 2 - 130)
            name = self.font_huge.render(self.t("player", n=winner), True, win_color)
            size = (int(name.get_width() * pulse), int(name.get_height() * pulse))
            name = pygame.transform.smoothscale(name, size)
            self._blit_center(name, w // 2, h // 2 + 20)
        else:
            self._text_with_shadow(self.font_huge, self.t("draw"), (255, 255, 255), w // 2, h // 2 - 40)

        vs_text = f"{p1_ratio * 100:.1f}%   vs   {p2_ratio * 100:.1f}%"
        self._text_with_shadow(self.font_medium, vs_text, (255, 255, 255), w // 2, h // 2 + 160)
        self._text_with_shadow(self.font_small, self.t("restart"), (220, 220, 220), w // 2, h - 50)
