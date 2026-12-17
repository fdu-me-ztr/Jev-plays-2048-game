import pygame
import math


class GameUI:

    def __init__(self, screen):

        self.screen = screen

        # ==========================
        # 界面颜色
        # ==========================

        self.background = (239, 244, 250)
        self.board_color = (35, 48, 70)
        self.empty_color = (58, 74, 98)

        self.text_color = (30, 41, 59)
        self.secondary_color = (100, 116, 139)
        self.accent_color = (8, 145, 178)

        self.colors = {
            -1: (15, 23, 42),
            0: (58, 74, 98),
            2: (207, 250, 254),
            4: (165, 243, 252),
            8: (103, 232, 249),
            16: (34, 211, 238),
            32: (6, 182, 212),
            64: (14, 165, 233),
            128: (59, 130, 246),
            256: (99, 102, 241),
            512: (139, 92, 246),
            1024: (168, 85, 247),
            2048: (236, 72, 153),
            4096: (225, 29, 72)
        }

        # ==========================
        # 棋盘参数
        # ==========================

        self.cell_size = 90
        self.gap = 10

        self.start_x = 30
        self.start_y = 100

        # ==========================
        # 动画时间，单位毫秒
        # ==========================

        self.move_duration = 150
        self.merge_duration = 160
        self.spawn_duration = 120
        self.score_duration = 500

        # ==========================
        # 字体
        # ==========================

        self.font = pygame.font.Font(None, 42)
        self.font.set_bold(True)

        self.title_font = pygame.font.Font(None, 48)
        self.title_font.set_bold(True)

        self.small_font = pygame.font.Font(None, 26)

        self.label_font = pygame.font.Font(None, 24)
        self.label_font.set_bold(True)

        self.number_font = pygame.font.Font(None, 40)
        self.number_font.set_bold(True)

        self.large_font = pygame.font.Font(None, 64)
        self.large_font.set_bold(True)

        self.tile_small_font = pygame.font.Font(None, 32)
        self.tile_small_font.set_bold(True)

        # 缓存数字文字
        self.text_cache = {}

        self.reset_animation()

    # ==========================
    # 清除动画状态
    # ==========================
    def reset_animation(self):

        self.animating = False

        self.animation_start = 0

        self.movements = []

        self.merge_positions = set()

        self.spawn_position = None

        self.score_gain = 0

        self.score_start = 0

    # ==========================
    # 绘制文字
    # ==========================
    def draw_text(self, text, font, color, x, y):

        surface = font.render(
            str(text), True, color
        )

        self.screen.blit(surface, (x, y))

    # ==========================
    # 获取方块的屏幕坐标
    # ==========================
    def get_position(self, row, col):

        x = (
            self.start_x
            + self.gap
            + col * (self.cell_size + self.gap)
        )

        y = (
            self.start_y
            + self.gap
            + row * (self.cell_size + self.gap)
        )

        return x, y

    # ==========================
    # 绘制单个数字方块
    # ==========================
    def draw_tile(self, value, x, y, scale=1.0):

        if value <= 0 or scale <= 0:
            return

        size = max(1, round(self.cell_size * scale))

        center_x = x + self.cell_size / 2
        center_y = y + self.cell_size / 2

        rect = pygame.Rect(
            0, 0, size, size
        )

        rect.center = (
            round(center_x),
            round(center_y)
        )

        color = self.colors.get(
            value, (192, 38, 211)
        )

        # 绘制方块
        pygame.draw.rect(
            self.screen,
            color,
            rect,
            border_radius=max(1, round(10 * scale))
        )

        # 文字颜色
        if value <= 32:
            text_color = (15, 23, 42)
        else:
            text_color = (255, 255, 255)

        # 缓存数字
        if value not in self.text_cache:

            if value >= 1024:
                font = self.tile_small_font
            else:
                font = self.font

            self.text_cache[value] = font.render(
                str(value),
                True,
                text_color
            )

        text = self.text_cache[value]

        # 数字同步缩放
        if scale != 1.0:

            width = max(
                1, round(text.get_width() * scale)
            )

            height = max(
                1, round(text.get_height() * scale)
            )

            text = pygame.transform.smoothscale(
                text,
                (width, height)
            )

        text_rect = text.get_rect(
            center=rect.center
        )

        self.screen.blit(text, text_rect)

    # ==========================
    # 绘制棋盘底板
    # ==========================
    def draw_background(self, game):

        board_size = (
            game.size * self.cell_size
            + (game.size + 1) * self.gap
        )

        pygame.draw.rect(
            self.screen,
            self.board_color,
            (
                self.start_x,
                self.start_y,
                board_size,
                board_size
            ),
            border_radius=15
        )

        for row in range(game.size):

            for col in range(game.size):

                x, y = self.get_position(row, col)

                rect = pygame.Rect(
                    x, y,
                    self.cell_size,
                    self.cell_size
                )

                if game.board[row][col] == -1:

                    pygame.draw.rect(
                        self.screen,
                        self.colors[-1],
                        rect,
                        border_radius=10
                    )

                    text = self.font.render(
                        "X",
                        True,
                        (148, 163, 184)
                    )

                    self.screen.blit(
                        text,
                        text.get_rect(center=rect.center)
                    )

                else:

                    pygame.draw.rect(
                        self.screen,
                        self.empty_color,
                        rect,
                        border_radius=10
                    )

    # ==========================
    # 计算所有数字的移动轨迹
    # ==========================
    def calculate_movements(self, board, direction):

        size = len(board)

        movements = []

        merge_positions = set()

        for i in range(size):

            # 根据移动方向获取坐标顺序
            if direction == "left":

                coords = [
                    (i, j) for j in range(size)
                ]

            elif direction == "right":

                coords = [
                    (i, j)
                    for j in reversed(range(size))
                ]

            elif direction == "up":

                coords = [
                    (j, i) for j in range(size)
                ]

            elif direction == "down":

                coords = [
                    (j, i)
                    for j in reversed(range(size))
                ]

            else:

                raise ValueError("Invalid direction")

            # 利用障碍物分割区域
            segments = []

            current = []

            for row, col in coords:

                if board[row][col] == -1:

                    if current:
                        segments.append(current)

                    current = []

                else:

                    current.append((row, col))

            if current:
                segments.append(current)

            # 分别处理每个区域
            for segment in segments:

                tiles = []

                for row, col in segment:

                    value = board[row][col]

                    if value > 0:

                        tiles.append(
                            (row, col, value)
                        )

                source = 0
                target = 0

                while source < len(tiles):

                    row, col, value = tiles[source]

                    target_row, target_col = segment[target]

                    # 记录第一个方块的轨迹
                    movements.append(
                        (
                            value,
                            row,
                            col,
                            target_row,
                            target_col
                        )
                    )

                    # 合并相同数字
                    if (
                        source + 1 < len(tiles)
                        and tiles[source + 1][2] == value
                    ):

                        row2, col2, value2 = tiles[source + 1]

                        # 第二个方块移动到同一个位置
                        movements.append(
                            (
                                value2,
                                row2,
                                col2,
                                target_row,
                                target_col
                            )
                        )

                        merge_positions.add(
                            (target_row, target_col)
                        )

                        source += 2

                    else:

                        source += 1

                    target += 1

        return movements, merge_positions

    # ==========================
    # 启动一次动画
    # ==========================
    def start_animation(
        self,
        old_board,
        predicted_board,
        new_board,
        direction,
        score_gain
    ):

        self.movements, self.merge_positions = (
            self.calculate_movements(
                old_board,
                direction
            )
        )

        # 寻找新生成的数字
        self.spawn_position = None

        for row in range(len(new_board)):

            for col in range(len(new_board)):

                if (
                    predicted_board[row][col] == 0
                    and new_board[row][col] > 0
                ):

                    self.spawn_position = (row, col)

        self.animation_start = pygame.time.get_ticks()

        self.animating = True

        self.score_gain = score_gain

        self.score_start = (
            self.animation_start + self.move_duration
        )

    # ==========================
    # 缓动函数
    # ==========================
    def ease_out(self, t):

        return 1 - (1 - t) ** 3

    # ==========================
    # 绘制移动及合并动画
    # ==========================
    def draw_animated_tiles(self, game):

        now = pygame.time.get_ticks()

        elapsed = now - self.animation_start

        # 第一阶段：移动动画
        if (
            self.animating
            and elapsed < self.move_duration
        ):

            progress = elapsed / self.move_duration

            progress = self.ease_out(progress)

            for movement in self.movements:

                value, r1, c1, r2, c2 = movement

                x1, y1 = self.get_position(r1, c1)

                x2, y2 = self.get_position(r2, c2)

                # 计算当前位置
                x = x1 + (x2 - x1) * progress

                y = y1 + (y2 - y1) * progress

                self.draw_tile(
                    value, x, y
                )

            return

        # 第二阶段：合并与新数字出现
        after_move = elapsed - self.move_duration

        duration = max(
            self.merge_duration,
            self.spawn_duration
        )

        if self.animating and after_move >= duration:

            self.animating = False

        for row in range(game.size):

            for col in range(game.size):

                value = game.board[row][col]

                if value <= 0:
                    continue

                x, y = self.get_position(row, col)

                scale = 1.0

                if self.animating:

                    # 合并弹跳效果
                    if (row, col) in self.merge_positions:

                        t = min(
                            1.0,
                            after_move / self.merge_duration
                        )

                        scale = (
                            1.0
                            + 0.18 * math.sin(math.pi * t)
                        )

                    # 新数字出现效果
                    elif (row, col) == self.spawn_position:

                        t = min(
                            1.0,
                            after_move / self.spawn_duration
                        )

                        scale = self.ease_out(t)

                self.draw_tile(
                    value, x, y, scale
                )

    # ==========================
    # 绘制得分浮动动画
    # ==========================
    def draw_score_animation(self):

        if self.score_gain <= 0:
            return

        elapsed = (
            pygame.time.get_ticks() - self.score_start
        )

        if elapsed < 0:
            return

        if elapsed >= self.score_duration:
            return

        progress = elapsed / self.score_duration

        y = 205 - 35 * progress

        alpha = int(
            255 * (1 - progress)
        )

        text = self.label_font.render(
            f"+{self.score_gain}",
            True,
            (16, 185, 129)
        )

        text.set_alpha(alpha)

        self.screen.blit(
            text, (695, round(y))
        )

    # ==========================
    # 右侧信息面板
    # ==========================
    def draw_panel(self, game):

        pygame.draw.rect(
            self.screen,
            (255, 255, 255),
            (565, 100, 210, 510),
            border_radius=15
        )

        self.draw_text(
            "HUMAN MODE",
            self.label_font,
            self.accent_color,
            585, 125
        )

        self.draw_text(
            "SCORE",
            self.label_font,
            self.secondary_color,
            585, 180
        )

        self.draw_text(
            game.score,
            self.number_font,
            self.text_color,
            585, 205
        )

        self.draw_text(
            "STEPS",
            self.label_font,
            self.secondary_color,
            585, 265
        )

        self.draw_text(
            game.steps,
            self.number_font,
            self.text_color,
            585, 290
        )

        self.draw_text(
            "MAX TILE",
            self.label_font,
            self.secondary_color,
            585, 350
        )

        self.draw_text(
            game.get_max_tile(),
            self.number_font,
            self.text_color,
            585, 375
        )

        pygame.draw.line(
            self.screen,
            (226, 232, 240),
            (585, 430),
            (755, 430),
            2
        )

        self.draw_text(
            "CONTROLS",
            self.label_font,
            self.secondary_color,
            585, 455
        )

        self.draw_text(
            "Arrows: Move",
            self.small_font,
            self.text_color,
            585, 490
        )

        self.draw_text(
            "R: Restart",
            self.small_font,
            self.text_color,
            585, 525
        )

        self.draw_text(
            "ESC: Exit",
            self.small_font,
            self.text_color,
            585, 560
        )

        self.draw_score_animation()

    # ==========================
    # 游戏结束界面
    # ==========================
    def draw_overlay(self, message):

        overlay = pygame.Surface(
            (510, 510),
            pygame.SRCALPHA
        )

        overlay.fill((15, 23, 42, 210))

        self.screen.blit(
            overlay,
            (self.start_x, self.start_y)
        )

        text = self.large_font.render(
            message,
            True,
            (255, 255, 255)
        )

        self.screen.blit(
            text,
            text.get_rect(center=(285, 320))
        )

        restart = self.small_font.render(
            "Press R to restart",
            True,
            (203, 213, 225)
        )

        self.screen.blit(
            restart,
            restart.get_rect(center=(285, 380))
        )

    # ==========================
    # 完整画面刷新
    # ==========================
    def draw(self, game, status="playing"):

        self.screen.fill(self.background)

        self.draw_text(
            "NUMBER MERGE",
            self.title_font,
            self.text_color,
            30, 30
        )

        self.draw_text(
            "JEV PROJECT",
            self.label_font,
            self.accent_color,
            590, 42
        )

        self.draw_background(game)

        self.draw_animated_tiles(game)

        self.draw_panel(game)

        # 等动画结束后显示胜负
        if not self.animating:

            if status == "win":

                self.draw_overlay("YOU WIN!")

            elif status == "game_over":

                self.draw_overlay("GAME OVER")