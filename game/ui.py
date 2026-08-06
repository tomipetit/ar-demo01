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
    "waiting_title": {"jp": "{n}人がカメラの前に立ってください", "en": "{n} players, stand in front of the camera"},
    "waiting_sub": {"jp": "左から順に {players}", "en": "From left: {players}"},
    "detected": {"jp": "検出中: {n}人", "en": "Detected: {n}"},
    "confirm_title": {"jp": "ターゲット確認中", "en": "Confirming targets"},
    "confirm_sub": {"jp": "そのまま {s} 秒映ってください", "en": "Stay visible for {s}s"},
    "go": {"jp": "スタート!", "en": "GO!"},
    "time": {"jp": "残り {s} 秒", "en": "TIME {s}s"},
    "winner": {"jp": "WINNER", "en": "WINNER"},
    "draw": {"jp": "引き分け!", "en": "DRAW!"},
    "player": {"jp": "Player{n}", "en": "Player{n}"},
    "restart": {"jp": "R: もう一度  /  ESC: 終了", "en": "R: Restart  /  ESC: Quit"},
    "camera_scan": {"jp": "カメラを検索中...", "en": "Scanning cameras..."},
    "camera_title": {"jp": "カメラを選択してください", "en": "Select a camera"},
    "camera_label": {"jp": "Camera {index}   ({pos}/{total})", "en": "Camera {index}   ({pos}/{total})"},
    "camera_help": {"jp": "←→: 切替   Enter: 決定   ESC: 終了", "en": "<- ->: Switch   Enter: OK   ESC: Quit"},
    "camera_no_signal": {"jp": "映像を取得できません", "en": "No signal"},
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

    # ---------- カメラ選択画面 ----------
    def draw_message(self, text):
        """画面中央にメッセージのみを表示する (カメラ検索中など)。"""
        w, h = self.screen.get_size()
        self.screen.fill((16, 16, 20))
        self._text_with_shadow(self.font_medium, text, (255, 255, 255), w // 2, h // 2)

    def draw_camera_select(self, preview, camera_index, position, total):
        """カメラ選択画面。preview はライブ映像のSurface (取得失敗時はNone)。"""
        w, h = self.screen.get_size()
        self.screen.fill((16, 16, 20))

        self._text_with_shadow(self.font_medium, self.t("camera_title"), (255, 255, 255), w // 2, 70)

        # プレビュー枠 (アスペクト比を保って収める)
        box_w, box_h = int(w * 0.62), int(h * 0.52)
        box_x, box_y = (w - box_w) // 2, 140
        if preview is not None:
            src_w, src_h = preview.get_size()
            scale = min(box_w / src_w, box_h / src_h)
            size = (max(1, int(src_w * scale)), max(1, int(src_h * scale)))
            scaled = pygame.transform.smoothscale(preview, size)
            self.screen.blit(scaled, scaled.get_rect(center=(box_x + box_w // 2, box_y + box_h // 2)))
        else:
            self._text_with_shadow(
                self.font_small, self.t("camera_no_signal"), (200, 200, 200), w // 2, box_y + box_h // 2
            )
        pygame.draw.rect(self.screen, (90, 90, 100), (box_x, box_y, box_w, box_h), width=3, border_radius=8)

        # カメラ名と切替の矢印
        label_y = box_y + box_h + 60
        label = self.t("camera_label", index=camera_index, pos=position, total=total)
        self._text_with_shadow(self.font_medium, label, (255, 255, 120), w // 2, label_y)
        if total > 1:
            arrow_color = (220, 220, 220)
            arrow_x = w // 2 - self.font_medium.size(label)[0] // 2 - 60
            self._text_with_shadow(self.font_medium, "<", arrow_color, arrow_x, label_y)
            self._text_with_shadow(self.font_medium, ">", arrow_color, w - arrow_x, label_y)

        self._text_with_shadow(self.font_small, self.t("camera_help"), (200, 200, 200), w // 2, h - 50)

    # ---------- 待機画面 ----------
    def draw_waiting(self, num_detected, player_count):
        w, h = self.screen.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        self.screen.blit(dim, (0, 0))
        self._text_with_shadow(self.font_medium, self.t("waiting_title", n=player_count), (255, 255, 255), w // 2, h // 2 - 60)
        players = " / ".join(f"Player{i}" for i in range(1, player_count + 1))
        self._text_with_shadow(self.font_small, self.t("waiting_sub", players=players), (220, 220, 220), w // 2, h // 2 + 10)
        self._text_with_shadow(self.font_small, self.t("detected", n=num_detected), (220, 220, 220), w // 2, h // 2 + 60)

    def draw_registration_confirm(self, remaining):
        w, h = self.screen.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 80))
        self.screen.blit(dim, (0, 0))
        seconds = max(0, int(math.ceil(remaining)))
        self._text_with_shadow(self.font_medium, self.t("confirm_title"), (255, 255, 255), w // 2, 72)
        self._text_with_shadow(self.font_small, self.t("confirm_sub", s=seconds), (255, 255, 120), w // 2, 128)

    # ---------- カウントダウン ----------
    def draw_countdown(self, remaining):
        w, h = self.screen.get_size()
        if remaining > 0:
            text = str(int(math.ceil(remaining)))
        else:
            text = self.t("go")
        self._text_with_shadow(self.font_huge, text, (255, 255, 90), w // 2, h // 2)

    # ---------- プレイ中HUD ----------
    def draw_hud(self, remaining_sec, coverages):
        w, _ = self.screen.get_size()
        player_count = len(coverages)

        # 残り時間 (中央上部)
        time_y = 92 if player_count == 3 else 40
        color = (255, 80, 80) if remaining_sec <= 5 else (255, 255, 255)
        self._text_with_shadow(self.font_medium, self.t("time", s=int(math.ceil(remaining_sec))), color, w // 2, time_y)

        # 各プレイヤーの塗り割合 (残り10秒以内は勝敗をわからなくするため非表示)
        if remaining_sec > config.HIDE_COVERAGE_LAST_SECONDS:
            if player_count == 2:
                positions = {1: 160, 2: w - 160}
            else:
                positions = {1: 150, 2: w // 2, 3: w - 150}
            for player_id, ratio in coverages.items():
                text = f"P{player_id} {ratio * 100:.1f}%"
                self._text_with_shadow(self.font_medium, text, config.PLAYER_COLORS[player_id], positions[player_id], 40)

        # 塗り合い状況バー
        bar_w, bar_h, y = w // 2, 18, 136 if player_count == 3 else 84
        x0 = (w - bar_w) // 2
        painted = sum(coverages.values())
        pygame.draw.rect(self.screen, (60, 60, 60), (x0, y, bar_w, bar_h), border_radius=6)
        if painted > 0:
            x = x0
            for player_id, ratio in coverages.items():
                segment_w = int(bar_w * ratio)
                if segment_w > 0:
                    pygame.draw.rect(self.screen, config.PLAYER_COLORS[player_id], (x, y, segment_w, bar_h), border_radius=6)
                    x += segment_w

    # ---------- 結果画面 ----------
    def draw_result(self, coverages):
        w, h = self.screen.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        self.screen.blit(dim, (0, 0))

        max_ratio = max(coverages.values())
        winners = [player_id for player_id, ratio in coverages.items() if ratio == max_ratio]
        winner = winners[0] if len(winners) == 1 else 0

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

        vs_text = "   vs   ".join(
            f"P{player_id} {ratio * 100:.1f}%" for player_id, ratio in coverages.items()
        )
        self._text_with_shadow(self.font_medium, vs_text, (255, 255, 255), w // 2, h // 2 + 160)
        self._text_with_shadow(self.font_small, self.t("restart"), (220, 220, 220), w // 2, h - 50)
