import os
import time
import json
import requests


class JevAgent:

    def __init__(self):

        # ==========================
        # API配置
        # ==========================

        self.api_key = os.getenv("TYPESAFE_API_KEY")

        if not self.api_key:

            raise ValueError(
                "未找到 TYPESAFE_API_KEY 环境变量"
            )

        self.url = "https://api.typesafe.ai/v1/systemone"

        self.model = "jev-latest"

        # ==========================
        # 创建HTTP长连接会话
        # ==========================

        self.session = requests.Session()

        self.session.headers.update({

            "Authorization": f"Bearer {self.api_key}",

            "Content-Type": "application/json"

        })

        # ==========================
        # 性能统计
        # ==========================

        self.api_calls = 0

        self.total_latency = 0

        self.total_input_tokens = 0

        self.total_output_tokens = 0

        # 最近一次决策结果
        self.last_result = None

        print("JEV Agent 初始化成功！")

    # ==========================
    # 构建模型输入
    # ==========================

    def build_state(self, board, valid_moves):

        board_text = "\n".join(
            str(row) for row in board
        )

        state = f"""
You are controlling a number merging puzzle game.

Game rules:

1. The board is a 5x5 matrix.

2. Zero represents an empty cell.

3. Negative one (-1) represents a fixed obstacle.
Tiles cannot move through the obstacle.

4. Positive numbers represent movable tiles.

5. Each move slides all tiles in one direction
until blocked.

6. Two equal tiles merge into a tile with twice
their original value.

7. Each tile can merge only once per move.

8. After every valid move, a new tile randomly
appears in an empty cell.
It is 2 with 90% probability and 4 with 10%.

9. The game ends when no valid moves remain.

Game objective:

Reach a tile of 2048 and maximize the total score.

Current board:

{board_text}

Available moves:

{valid_moves}

Choose the best next move.
"""

        return state

    # ==========================
    # 构建JEV决策问题
    # ==========================

    def build_question(self, valid_moves):

        all_criteria = {

            "up":
                "Slide all movable tiles upward.",

            "down":
                "Slide all movable tiles downward.",

            "left":
                "Slide all movable tiles to the left.",

            "right":
                "Slide all movable tiles to the right."

        }

        # 仅保留当前有效方向
        criteria = {

            action: all_criteria[action]

            for action in valid_moves

        }

        question = {

            "type": "choice",

            "instructions": (
                "Choose the best valid move to reach "
                "2048 and maximize the game score."
            ),

            "criteria": criteria

        }

        return question

    # ==========================
    # 调用JEV进行决策
    # ==========================

    def decide(self, board, valid_moves):

        if not valid_moves:

            return None

        # 当只有一个有效方向时直接执行
        if len(valid_moves) == 1:

            action = valid_moves[0]

            result = {

                "action": action,

                "confidence": None,

                "probabilities": {},

                "latency": 0,

                "input_tokens": 0,

                "output_tokens": 0,

                "model": "forced_move"

            }

            self.last_result = result

            return result

        # 构建模型输入
        state = self.build_state(
            board,
            valid_moves
        )

        question = self.build_question(
            valid_moves
        )

        # 构建请求数据
        payload = {

            "model": self.model,

            "state": state,

            "questions": {

                "action": question

            }

        }

        try:

            # 开始计时
            start_time = time.perf_counter()

            # 发送API请求
            response = self.session.post(

                self.url,

                json=payload,

                timeout=30

            )

            # 结束计时
            end_time = time.perf_counter()

            latency = (
                end_time - start_time
            ) * 1000

            # 判断请求是否成功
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

            # 解析JSON数据
            data = response.json()

            answer = data["answers"]["action"]

            # 提取模型判断结果
            action = answer["choice"]

            confidence = answer.get(
                "confidence", None
            )

            probabilities = answer.get(
                "probabilities", {}
            )

            # 检查返回动作是否合法
            if action not in valid_moves:

                print("JEV返回了无效动作")

                return None

            # 获取Token消耗
            usage = data.get("usage", {})

            input_tokens = usage.get(
                "input_tokens", 0
            )

            output_tokens = usage.get(
                "output_tokens", 0
            )

            # 更新统计信息
            self.api_calls += 1

            self.total_latency += latency

            self.total_input_tokens += input_tokens

            self.total_output_tokens += output_tokens

            # 保存本次决策结果
            result = {

                "action": action,

                "confidence": confidence,

                "probabilities": probabilities,

                "latency": latency,

                "input_tokens": input_tokens,

                "output_tokens": output_tokens,

                "model": data.get(
                    "model", self.model
                )

            }

            self.last_result = result

            return result

        except requests.exceptions.RequestException as e:

            print("网络请求异常：", e)

            return None

        except (KeyError, ValueError, TypeError) as e:

            print("返回数据解析异常：", e)

            return None

    # ==========================
    # 获取平均响应延迟
    # ==========================

    def get_average_latency(self):

        if self.api_calls == 0:

            return 0

        return (
            self.total_latency / self.api_calls
        )

    # ==========================
    # 打印性能统计
    # ==========================

    def print_statistics(self):

        print("\n========== JEV Statistics ==========")

        print(
            "成功API调用次数：",
            self.api_calls
        )

        print(
            f"平均响应延迟："
            f"{self.get_average_latency():.2f} ms"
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

        print("====================================")

    # ==========================
    # 关闭HTTP会话
    # ==========================

    def close(self):

        self.session.close()


# =========================================
# 独立测试JEV模型
# =========================================

if __name__ == "__main__":

    from game import Game

    # 创建游戏
    game = Game()

    # 创建JEV模型对象
    agent = JevAgent()

    # 设置测试棋盘
    game.board = [

        [2, 2, 4, 8, 16],

        [0, 4, 4, 8, 16],

        [0, 0, -1, 4, 8],

        [0, 0, 0, 2, 4],

        [0, 0, 0, 0, 2]

    ]

    print("\n当前棋盘：")

    game.print_board()

    # 获取棋盘
    board = game.get_board()

    # 获取有效动作
    valid_moves = game.get_valid_moves()

    print("有效动作：", valid_moves)

    print("\n正在请求JEV模型...\n")

    # 调用模型
    result = agent.decide(
        board,
        valid_moves
    )

    if result is not None:

        print("========== JEV Decision ==========")

        print("模型版本：", result["model"])

        print("选择方向：", result["action"])

        if result["confidence"] is not None:

            print(
                f"置信度："
                f"{result['confidence'] * 100:.2f}%"
            )

        print(
            f"响应延迟："
            f"{result['latency']:.2f} ms"
        )

        print(
            "输入Tokens：",
            result["input_tokens"]
        )

        print(
            "输出Tokens：",
            result["output_tokens"]
        )

        print("\n各方向概率：")

        for action, probability in (
            result["probabilities"].items()
        ):

            print(
                f"{action:8s}: "
                f"{probability * 100:.2f}%"
            )

        print("==================================")

        # 执行JEV选择的动作
        game.move(result["action"])

        print("\n执行决策后的棋盘：")

        game.print_board()

        # 输出统计信息
        agent.print_statistics()

    else:

        print("JEV决策失败！")

    agent.close()