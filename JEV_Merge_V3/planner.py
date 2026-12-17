import math
import random
import time
import copy

from game import Game


class GamePlanner:

    def __init__(self, rollouts=12, depth=8):

        # 每个方向的模拟次数
        self.rollouts = rollouts

        # 每次模拟的未来步数
        self.depth = depth

        # 独立随机数生成器
        # 避免模拟影响真实游戏的随机数字
        self.rng = random.Random()

        # 记录计算耗时
        self.last_planning_time = 0

    # ==================================================
    # 创建模拟游戏对象
    # ==================================================

    def create_game(self, board):

        # 跳过Game初始化中的随机数字生成
        game = Game.__new__(Game)

        game.size = len(board)

        game.board = [row[:] for row in board]

        game.score = 0

        game.steps = 0

        return game

    # ==================================================
    # 模拟随机生成数字
    # ==================================================

    def spawn_tile(self, board):

        empty = []

        size = len(board)

        for r in range(size):

            for c in range(size):

                if board[r][c] == 0:

                    empty.append((r, c))

        if empty:

            r, c = self.rng.choice(empty)

            board[r][c] = (
                2 if self.rng.random() < 0.9 else 4
            )

    # ==================================================
    # 获取最大数字
    # ==================================================

    def get_max_tile(self, board):

        return max(max(row) for row in board)

    # ==================================================
    # 统计空格
    # ==================================================

    def count_empty(self, board):

        return sum(
            row.count(0) for row in board
        )

    # ==================================================
    # 计算合并链
    # ==================================================

    def get_merge_chain(self, board):

        tiles = [

            value

            for row in board

            for value in row

            if value > 0

        ]

        if not tiles:

            return 0

        largest = max(tiles)

        chain_length = 0

        target = largest // 2

        while target >= 2:

            if target in tiles:

                chain_length += 1

                target //= 2

            else:

                break

        return chain_length

    # ==================================================
    # 分析棋盘特征
    # ==================================================

    def get_features(self, board):

        size = len(board)

        largest = self.get_max_tile(board)

        empty = self.count_empty(board)

        chain = self.get_merge_chain(board)

        max_count = 0

        merge_pairs = 0

        large_merge_pairs = 0

        hierarchy = 0

        smoothness = 0

        monotonicity = 0

        for r in range(size):

            for c in range(size):

                value = board[r][c]

                if value <= 0:

                    continue

                if value == largest:

                    max_count += 1

                level = math.log2(value)

                # 只检查右侧和下侧，避免重复计算
                for dr, dc in [(0, 1), (1, 0)]:

                    nr = r + dr

                    nc = c + dc

                    if nr >= size or nc >= size:

                        continue

                    neighbor = board[nr][nc]

                    if neighbor <= 0:

                        continue

                    neighbor_level = math.log2(
                        neighbor
                    )

                    difference = abs(
                        level - neighbor_level
                    )

                    # 平滑程度
                    smoothness -= difference

                    # 相同数字可以进行合并
                    if value == neighbor:

                        merge_pairs += 1

                        if value >= largest / 2:

                            large_merge_pairs += 1

                    # 相邻数字相差一个等级
                    if difference == 1:

                        hierarchy += 1

                    # 横向数字向右增大
                    if dc == 1:

                        if level > neighbor_level:

                            monotonicity -= (
                                level - neighbor_level
                            )

                    # 纵向数字向上增大
                    if dr == 1:

                        if neighbor_level > level:

                            monotonicity -= (
                                neighbor_level - level
                            )

        # 最大数字是否在右上角
        corner = int(
            board[0][size - 1] == largest
        )

        # 剩余数字中最大的数字
        tiles = sorted(

            [
                v
                for row in board
                for v in row
                if v > 0
            ],

            reverse=True

        )

        second_largest = (
            tiles[1] if len(tiles) > 1 else 0
        )

        return {

            "max_tile": largest,

            "second_largest": second_largest,

            "max_count": max_count,

            "empty": empty,

            "chain": chain,

            "merge_pairs": merge_pairs,

            "large_merge_pairs": large_merge_pairs,

            "hierarchy": hierarchy,

            "corner": corner,

            "smoothness": smoothness,

            "monotonicity": monotonicity

        }

    # ==================================================
    # 局面评价函数
    # 用于未来模拟期间的本地决策
    # ==================================================

    def evaluate_board(self, board):

        f = self.get_features(board)

        if f["max_tile"] >= 2048:

            return 1000000

        max_level = math.log2(
            max(2, f["max_tile"])
        )

        second_level = math.log2(
            max(1, f["second_largest"])
        )

        value = 0

        # 最大数字等级
        value += max_level * 250

        # 第二大数字的构建进度
        value += second_level * 45

        # 空格数量
        value += f["empty"] * 30

        # 最大数字保持在角落
        value += f["corner"] * 100

        # 连续合并链
        value += f["chain"] * 12

        # 普通合并机会
        value += f["merge_pairs"] * 12

        # 大数字合并机会
        value += f["large_merge_pairs"] * 40

        # 相邻数字等级关系
        value += f["hierarchy"] * 5

        # 数字平滑程度
        value += f["smoothness"] * 3

        # 数字排列有序程度
        value += f["monotonicity"] * 8

        # 已存在第二个最大数字
        if f["max_count"] >= 2:

            value += 80

        return value

    # ==================================================
    # 模拟过程中的本地动作选择
    # ==================================================

    def choose_local_move(self, board):

        game = self.create_game(board)

        candidates = []

        for action in (
            "up", "down", "left", "right"
        ):

            new_board, _ = game.simulate_move(
                action
            )

            if new_board == board:

                continue

            value = self.evaluate_board(
                new_board
            )

            candidates.append(
                (value, action, new_board)
            )

        if not candidates:

            return None

        best_value = max(
            item[0] for item in candidates
        )

        best_candidates = [

            item

            for item in candidates

            if item[0] == best_value

        ]

        # 相同评价时随机选择
        return self.rng.choice(best_candidates)

    # ==================================================
    # 单次未来模拟
    # ==================================================

    def rollout(self, initial_board, target):

        board = [
            row[:] for row in initial_board
        ]

        # 真实游戏在动作后会生成随机数字
        self.spawn_tile(board)

        reached_target = (
            self.get_max_tile(board) >= target
        )

        survived_steps = 0

        alive = True

        for step in range(self.depth):

            if self.get_max_tile(board) >= 2048:

                break

            result = self.choose_local_move(
                board
            )

            if result is None:

                alive = False

                break

            _, action, board = result

            self.spawn_tile(board)

            survived_steps += 1

            if self.get_max_tile(board) >= target:

                reached_target = True

        # 检查最终状态
        final_game = self.create_game(board)

        final_max = self.get_max_tile(board)

        if final_max < 2048:

            alive = not final_game.is_game_over()

        return {

            "target_reached": reached_target,

            "win": final_max >= 2048,

            "alive": alive,

            "steps": survived_steps,

            "max_tile": final_max,

            "empty": self.count_empty(board),

            "evaluation": self.evaluate_board(board)

        }

    # ==================================================
    # 分析全部有效方向
    # ==================================================

    def analyze(self, board, valid_moves):

        start = time.perf_counter()

        game = self.create_game(board)

        current_max = self.get_max_tile(board)

        target = min(
            current_max * 2,
            2048
        )

        results = {}

        for action in valid_moves:

            # 计算当前动作的确定性结果
            predicted_board, _ = game.simulate_move(
                action
            )

            features = self.get_features(
                predicted_board
            )

            simulations = []

            for _ in range(self.rollouts):

                result = self.rollout(

                    predicted_board,

                    target

                )

                simulations.append(result)

            n = len(simulations)

            target_rate = sum(
                s["target_reached"]
                for s in simulations
            ) / n

            win_rate = sum(
                s["win"]
                for s in simulations
            ) / n

            survival_rate = sum(
                s["alive"]
                for s in simulations
            ) / n

            average_empty = sum(
                s["empty"]
                for s in simulations
            ) / n

            average_max = sum(
                s["max_tile"]
                for s in simulations
            ) / n

            average_steps = sum(
                s["steps"]
                for s in simulations
            ) / n

            results[action] = {

                "max_tile": features["max_tile"],

                "second_largest":
                    features["second_largest"],

                "max_count": features["max_count"],

                "empty": features["empty"],

                "chain": features["chain"],

                "merge_pairs":
                    features["merge_pairs"],

                "large_merge_pairs":
                    features["large_merge_pairs"],

                "corner": features["corner"],

                "monotonicity":
                    features["monotonicity"],

                "target_rate":
                    round(target_rate, 4),

                "win_rate":
                    round(win_rate, 4),

                "survival_rate":
                    round(survival_rate, 4),

                "average_empty":
                    round(average_empty, 2),

                "average_max":
                    round(average_max, 2),

                "average_steps":
                    round(average_steps, 2)

            }

        self.last_planning_time = (
            time.perf_counter() - start
        ) * 1000

        return {

            "current_max": current_max,

            "target": target,

            "depth": self.depth,

            "rollouts": self.rollouts,

            "actions": results

        }


# ==================================================
# 独立测试本地算法，不调用API
# ==================================================

if __name__ == "__main__":

    import json

    game = Game()

    game.board = [

        [2, 4, 8, 128, 256],

        [0, 2, 4, 64, 128],

        [0, 0, -1, 32, 64],

        [0, 0, 0, 16, 32],

        [0, 0, 0, 8, 16]

    ]

    planner = GamePlanner(

        rollouts=12,

        depth=8

    )

    game.print_board()

    results = planner.analyze(

        game.get_board(),

        game.get_valid_moves()

    )

    print(

        json.dumps(

            results,

            indent=4,

            ensure_ascii=False

        )

    )

    print(

        f"\n本地算法计算时间："

        f"{planner.last_planning_time:.2f} ms"

    )