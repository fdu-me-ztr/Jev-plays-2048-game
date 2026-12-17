import random


class Game:

    def __init__(self):

        self.size = 5

        self.reset()

    # ==========================
    # 初始化游戏
    # ==========================
    def reset(self):

        self.score = 0

        self.steps = 0

        self.board = [
            [0 for _ in range(self.size)]
            for _ in range(self.size)
        ]

        # 设置中心障碍物
        self.board[2][2] = -1

        # 初始生成两个数字
        self.add_number()
        self.add_number()

    # ==========================
    # 随机生成数字
    # ==========================
    def add_number(self):

        empty_cells = []

        for i in range(self.size):

            for j in range(self.size):

                if self.board[i][j] == 0:

                    empty_cells.append((i, j))

        if empty_cells:

            row, col = random.choice(empty_cells)

            self.board[row][col] = (
                2 if random.random() < 0.9 else 4
            )

    # ==========================
    # 获取当前棋盘
    # ==========================
    def get_board(self):

        return [row[:] for row in self.board]

    # ==========================
    # 获取当前得分
    # ==========================
    def get_score(self):

        return self.score

    # ==========================
    # 获取最大数字
    # ==========================
    def get_max_tile(self):

        return max(
            max(row) for row in self.board
        )

    # ==========================
    # 打印棋盘
    # ==========================
    def print_board(self):

        print("-" * 30)

        for row in self.board:

            print(row)

        print("Score:", self.score)
        print("Steps:", self.steps)

        print("-" * 30)

    # ==========================
    # 合并无障碍物的数字段
    # ==========================
    def merge_segment(self, segment):

        length = len(segment)

        # 去除空格
        numbers = [
            x for x in segment if x != 0
        ]

        merged = []

        score_gain = 0

        i = 0

        while i < len(numbers):

            if (
                i + 1 < len(numbers)
                and numbers[i] == numbers[i + 1]
            ):

                value = numbers[i] * 2

                merged.append(value)

                score_gain += value

                i += 2

            else:

                merged.append(numbers[i])

                i += 1

        # 补零
        merged += [0] * (length - len(merged))

        return merged, score_gain

    # ==========================
    # 合并包含障碍物的一行
    # ==========================
    def merge_line(self, line):

        result = []

        segment = []

        total_score = 0

        for value in line:

            if value == -1:

                merged, score = self.merge_segment(
                    segment
                )

                result.extend(merged)

                total_score += score

                result.append(-1)

                segment = []

            else:

                segment.append(value)

        merged, score = self.merge_segment(
            segment
        )

        result.extend(merged)

        total_score += score

        return result, total_score

    # ==========================
    # 模拟移动
    # 不改变真实棋盘
    # ==========================
    def simulate_move(self, direction):

        if direction not in (
            "left", "right", "up", "down"
        ):

            raise ValueError("Invalid direction")

        new_board = [
            [0 for _ in range(self.size)]
            for _ in range(self.size)
        ]

        total_score = 0

        for i in range(self.size):

            # 获取一行或一列
            if direction in ("left", "right"):

                line = self.board[i][:]

            else:

                line = [
                    self.board[j][i]
                    for j in range(self.size)
                ]

            # 反转
            if direction in ("right", "down"):

                line.reverse()

            # 合并
            merged, score = self.merge_line(line)

            total_score += score

            # 恢复方向
            if direction in ("right", "down"):

                merged.reverse()

            # 写入新棋盘
            if direction in ("left", "right"):

                new_board[i] = merged

            else:

                for j in range(self.size):

                    new_board[j][i] = merged[j]

        return new_board, total_score

    # ==========================
    # 执行真实移动
    # ==========================
    def move(self, direction):

        new_board, score_gain = self.simulate_move(
            direction
        )

        # 判断是否为有效移动
        if new_board == self.board:

            return False

        # 更新棋盘
        self.board = new_board

        # 更新得分
        self.score += score_gain

        # 更新步数
        self.steps += 1

        # 新增随机数字
        self.add_number()

        return True

    # ==========================
    # 获取所有有效动作
    # ==========================
    def get_valid_moves(self):

        valid_moves = []

        directions = [
            "up", "down", "left", "right"
        ]

        for direction in directions:

            new_board, _ = self.simulate_move(
                direction
            )

            if new_board != self.board:

                valid_moves.append(direction)

        return valid_moves

    # ==========================
    # 判断游戏失败
    # ==========================
    def is_game_over(self):

        return len(self.get_valid_moves()) == 0

    # ==========================
    # 判断游戏胜利
    # ==========================
    def is_win(self):

        return self.get_max_tile() >= 2048