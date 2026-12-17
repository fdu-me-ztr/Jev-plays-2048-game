import os
import time
import json
import requests

from planner import GamePlanner


class JevAgent:

    def __init__(self):

        self.api_key = os.getenv(
            "TYPESAFE_API_KEY"
        )

        if not self.api_key:

            raise ValueError(
                "未找到TYPESAFE_API_KEY"
            )

        self.url = (
            "https://api.typesafe.ai/v1/systemone"
        )

        self.model = "jev-latest"

        self.session = requests.Session()

        self.session.headers.update({

            "Authorization":
                f"Bearer {self.api_key}",

            "Content-Type":
                "application/json"

        })

        # ==========================
        # 初始化V3规划器
        # ==========================

        self.planner = GamePlanner(

            rollouts=12,

            depth=8

        )

        self.api_calls = 0

        self.total_latency = 0

        self.total_input_tokens = 0

        self.total_output_tokens = 0

        self.total_planning_time = 0

        self.planning_calls = 0

        self.last_result = None

        print("JEV V3 Agent 初始化成功！")

    # ==========================
    # 构建模型输入
    # ==========================

    def build_state(self, board, analysis):

        board_text = "\n".join(
            str(row) for row in board
        )

        current_max = analysis["current_max"]

        target = analysis["target"]

        action_text = ""

        for action, data in (
            analysis["actions"].items()
        ):

            action_text += f"""
{action.upper()}:

Maximum tile: {data["max_tile"]}
Second largest tile: {data["second_largest"]}
Number of maximum tiles: {data["max_count"]}
Empty cells: {data["empty"]}
Merge chain length: {data["chain"]}
Adjacent equal pairs: {data["merge_pairs"]}
Large equal pairs: {data["large_merge_pairs"]}
Largest tile in top-right: {data["corner"]}
Ordering score: {data["monotonicity"]}
Next target rate: {data["target_rate"]:.1%}
Reach 2048 rate: {data["win_rate"]:.1%}
Survival rate: {data["survival_rate"]:.1%}
Future average empty cells: {data["average_empty"]}
Future average maximum tile: {data["average_max"]}
"""

        state = f"""
You control a 5x5 number merging game.

PRIMARY OBJECTIVE:
Reach the tile 2048.

Game score is NOT the objective.

Current maximum tile: {current_max}
Next milestone: {target}

Build another tile equal to the largest tile,
then merge them to reach the next milestone.

RULES:

0 is an empty cell.
-1 is a fixed obstacle.
Equal tiles merge when pushed together.
A random 2 or 4 appears after each valid move.

CURRENT BOARD:

{board_text}

Python has simulated each valid action.

Each action has {analysis["rollouts"]} simulations
with up to {analysis["depth"]} future moves.

The statistics estimate short-horizon outcomes.
They are not guaranteed future results.

DECISION PRIORITIES:

1. Reach 2048.

2. Avoid actions that lead to game over.

3. Increase the probability of reaching
the next milestone.

4. Build a second tile equal to the largest tile.

5. Preserve a useful chain of descending
tile values.

6. Keep large tiles together and maintain
an ordered board.

7. Preserve empty cells for future moves.

8. Prefer keeping the maximum tile in
the top-right corner when beneficial.

9. If milestone rates are all zero,
compare survival, merge potential,
future empty cells and tile organization.

10. Higher ordering scores are better.
A corner value of 1 means the maximum tile
is in the top-right corner.

ACTION ANALYSIS:

{action_text}

Choose the action with the best long-term
potential to reach 2048.
"""

        return state

    # ==========================
    # 构建问题
    # ==========================

    def build_question(self, valid_moves):

        descriptions = {

            "up":
                "Choose the simulated UP outcome.",

            "down":
                "Choose the simulated DOWN outcome.",

            "left":
                "Choose the simulated LEFT outcome.",

            "right":
                "Choose the simulated RIGHT outcome."

        }

        return {

            "type": "choice",

            "instructions": (
                "Select the move most likely to "
                "eventually reach 2048. "
                "Use the simulation results."
            ),

            "criteria": {

                action: descriptions[action]

                for action in valid_moves

            }

        }

    # ==========================
    # 本地确定性动作
    # ==========================

    def local_result(self, action, reason):

        result = {

            "action": action,

            "confidence": None,

            "probabilities": {},

            "latency": 0,

            "input_tokens": 0,

            "output_tokens": 0,

            "model": reason

        }

        self.last_result = result

        return result

    # ==========================
    # JEV决策
    # ==========================

    def decide(self, board, valid_moves):

        if not valid_moves:

            return None

        # 仅有一个可用方向
        if len(valid_moves) == 1:

            return self.local_result(

                valid_moves[0],

                "forced_move"

            )

        # ==========================
        # 直接检查是否可以通关
        # ==========================

        game = self.planner.create_game(board)

        for action in valid_moves:

            predicted, _ = game.simulate_move(
                action
            )

            if self.planner.get_max_tile(
                predicted
            ) >= 2048:

                return self.local_result(

                    action,

                    "winning_move"

                )

        # ==========================
        # Python未来模拟
        # ==========================

        print("\nPython正在模拟未来棋盘...")

        analysis = self.planner.analyze(

            board,

            valid_moves

        )

        planning_time = (
            self.planner.last_planning_time
        )

        self.total_planning_time += planning_time

        self.planning_calls += 1

        print("\n========== V3 Planning ==========")

        print(
            "当前最大数字：",
            analysis["current_max"]
        )

        print(
            "下一阶段目标：",
            analysis["target"]
        )

        print(
            f"本地计算耗时：{planning_time:.2f} ms"
        )

        for action, data in (
            analysis["actions"].items()
        ):

            print(

                f"{action:6s} | "

                f"目标达成："
                f"{data['target_rate']:.1%} | "

                f"生存率："
                f"{data['survival_rate']:.1%} | "

                f"未来空格："
                f"{data['average_empty']:.1f} | "

                f"合并链："
                f"{data['chain']}"

            )

        print("=================================")

        # ==========================
        # 构建模型输入
        # ==========================

        state = self.build_state(
            board,
            analysis
        )

        question = self.build_question(
            valid_moves
        )

        payload = {

            "model": self.model,

            "state": state,

            "questions": {

                "action": question

            }

        }

        try:

            start = time.perf_counter()

            response = self.session.post(

                self.url,

                json=payload,

                timeout=30

            )

            latency = (
                time.perf_counter() - start
            ) * 1000

            if response.status_code != 200:

                print(
                    "API调用失败：",
                    response.status_code
                )

                print(
                    response.text.replace(
                        self.api_key, "***"
                    )[:500]
                )

                return None

            data = response.json()

            answer = data["answers"]["action"]

            action = answer["choice"]

            if action not in valid_moves:

                print("模型返回无效方向")

                return None

            usage = data.get("usage", {})

            input_tokens = usage.get(
                "input_tokens", 0
            )

            output_tokens = usage.get(
                "output_tokens", 0
            )

            self.api_calls += 1

            self.total_latency += latency

            self.total_input_tokens += input_tokens

            self.total_output_tokens += output_tokens

            result = {

                "action": action,

                "confidence": answer.get(
                    "confidence"
                ),

                "probabilities": answer.get(
                    "probabilities", {}
                ),

                "latency": latency,

                "planning_time": planning_time,

                "input_tokens": input_tokens,

                "output_tokens": output_tokens,

                "model": data.get(
                    "model", self.model
                )

            }

            self.last_result = result

            print(

                f"本次总决策耗时："

                f"{planning_time + latency:.2f} ms"

            )

            return result

        except requests.exceptions.RequestException as e:

            print("网络请求失败：", e)

            return None

        except (KeyError, ValueError, TypeError) as e:

            print("数据解析失败：", e)

            return None

    # ==========================
    # 获取平均API延迟
    # ==========================

    def get_average_latency(self):

        if self.api_calls == 0:

            return 0

        return (
            self.total_latency / self.api_calls
        )

    # ==========================
    # 获取平均本地计算延迟
    # ==========================

    def get_average_planning_time(self):

        if self.planning_calls == 0:

            return 0

        return (

            self.total_planning_time
            / self.planning_calls

        )

    # ==========================
    # 统计信息
    # ==========================

    def print_statistics(self):

        print("\n========== JEV V3 Statistics ==========")

        print(
            "成功API调用次数：",
            self.api_calls
        )

        print(
            "本地规划次数：",
            self.planning_calls
        )

        print(

            f"平均API响应延迟："

            f"{self.get_average_latency():.2f} ms"

        )

        print(

            f"平均Python计算延迟："

            f"{self.get_average_planning_time():.2f} ms"

        )

        print(

            f"平均决策延迟估计："

            f"{self.get_average_latency() + self.get_average_planning_time():.2f} ms"

        )

        print(
            "累计输入Tokens：",
            self.total_input_tokens
        )

        print(
            "累计输出Tokens：",
            self.total_output_tokens
        )

        print(

            "累计Tokens：",

            self.total_input_tokens
            + self.total_output_tokens

        )

        print("=======================================")

    def close(self):

        self.session.close()


# =========================================
# 独立测试
# =========================================

if __name__ == "__main__":

    from game import Game

    game = Game()

    agent = JevAgent()

    game.board = [

        [2, 4, 8, 128, 256],

        [0, 2, 4, 64, 128],

        [0, 0, -1, 32, 64],

        [0, 0, 0, 16, 32],

        [0, 0, 0, 8, 16]

    ]

    print("\n当前棋盘：")

    game.print_board()

    result = agent.decide(

        game.get_board(),

        game.get_valid_moves()

    )

    if result:

        print("\nJEV最终决策：")

        print(

            json.dumps(

                result,

                indent=4,

                ensure_ascii=False

            )

        )

        game.move(result["action"])

        print("\n移动后的棋盘：")

        game.print_board()

    agent.print_statistics()

    agent.close()