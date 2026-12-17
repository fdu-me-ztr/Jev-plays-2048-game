import pygame
import random

from concurrent.futures import ThreadPoolExecutor

from game import Game
from ui import GameUI
from jev_agent import JevAgent


def main():

    # ==========================
    # 初始化游戏
    # ==========================

    pygame.init()

    WIDTH = 800
    HEIGHT = 650

    screen = pygame.display.set_mode(
        (WIDTH, HEIGHT)
    )

    pygame.display.set_caption(
        "JEV - Number Merge"
    )

    game = Game()

    ui = GameUI(screen)

    clock = pygame.time.Clock()

    # ==========================
    # 初始化JEV
    # ==========================

    agent = None

    try:

        agent = JevAgent()

    except ValueError as e:

        print(e)

        print("JEV不可用，仍可使用人工和随机模式")

    # 创建后台工作线程
    executor = ThreadPoolExecutor(
        max_workers=1
    )

    # 当前API任务
    future = None

    # 用于识别过期的模型决策
    generation = 0

    request_generation = None

    request_board = None

    # ==========================
    # 游戏状态
    # ==========================

    running = True

    status = "playing"

    mode = "HUMAN"

    paused = False

    single_step = False

    pending_direction = None

    # 随机模式移动间隔
    random_delay = 500

    last_random_time = 0

    # ==========================
    # 方向键映射
    # ==========================

    key_map = {

        pygame.K_LEFT: "left",

        pygame.K_RIGHT: "right",

        pygame.K_UP: "up",

        pygame.K_DOWN: "down"

    }

    # ==========================
    # 打印快捷键说明
    # ==========================

    print("\n========== CONTROLS ==========")

    print("H : 人工控制")

    print("J : JEV自动控制")

    print("T : 随机自动控制")

    print("N : JEV单步决策")

    print("P : 暂停或继续")

    print("R : 重置游戏")

    print("ESC : 退出游戏")

    print("==============================\n")

    game.print_board()

    # ==========================
    # 游戏主循环
    # ==========================

    while running:

        current_time = pygame.time.get_ticks()

        # ==========================
        # 监听键盘事件
        # ==========================

        for event in pygame.event.get():

            if event.type == pygame.QUIT:

                running = False

            elif event.type == pygame.KEYDOWN:

                # ESC退出
                if event.key == pygame.K_ESCAPE:

                    running = False

                # R重置
                elif event.key == pygame.K_r:

                    game.reset()

                    ui.reset_animation()

                    status = "playing"

                    paused = False

                    mode = "HUMAN"

                    pending_direction = None

                    single_step = False

                    generation += 1

                    print("\n游戏已重置！")

                    game.print_board()

                # H人工控制
                elif event.key == pygame.K_h:

                    mode = "HUMAN"

                    paused = False

                    single_step = False

                    pending_direction = None

                    generation += 1

                    print("\n切换至人工控制模式")

                # J模型自动控制
                elif event.key == pygame.K_j:

                    if agent is None:

                        print("JEV未初始化")

                        continue

                    mode = "JEV"

                    paused = False

                    single_step = False

                    pending_direction = None

                    generation += 1

                    print("\n切换至JEV自动控制模式")

                # T随机控制
                elif event.key == pygame.K_t:

                    mode = "RANDOM"

                    paused = False

                    single_step = False

                    pending_direction = None

                    generation += 1

                    print("\n切换至随机控制模式")

                # P暂停与继续
                elif event.key == pygame.K_p:

                    paused = not paused

                    generation += 1

                    pending_direction = None

                    single_step = False

                    if paused:

                        print("\n游戏暂停")

                    else:

                        print("\n游戏继续")

                # N单步决策
                elif event.key == pygame.K_n:

                    if agent is None:

                        print("JEV未初始化")

                        continue

                    if (
                        status == "playing"
                        and future is None
                        and not ui.animating
                    ):

                        mode = "STEP"

                        paused = False

                        generation += 1

                        pending_direction = None

                        single_step = True

                        print("\n执行JEV单步决策")

                # 人工方向键控制
                elif (
                    event.key in key_map
                    and mode == "HUMAN"
                    and not paused
                    and status == "playing"
                ):

                    pending_direction = (
                        key_map[event.key]
                    )

        if not running:

            break

        # ==========================
        # 接收后台JEV决策结果
        # ==========================

        if (
            future is not None
            and future.done()
        ):

            try:

                result = future.result()

            except Exception as e:

                print("JEV任务异常：", e)

                result = None

            future = None

            # 检查是不是当前棋盘的有效决策
            if (
                request_generation == generation
                and request_board == game.get_board()
                and status == "playing"
                and not paused
                and mode in ("JEV", "STEP")
            ):

                if result is not None:

                    action = result["action"]

                    if action in game.get_valid_moves():

                        pending_direction = action

                        print(
                            "\n========== JEV Decision =========="
                        )

                        print(
                            "模型：",
                            result["model"]
                        )

                        print(
                            "动作：",
                            action
                        )

                        confidence = result["confidence"]

                        if confidence is not None:

                            print(
                                f"置信度："
                                f"{confidence * 100:.2f}%"
                            )

                        print(
                            f"响应时间："
                            f"{result['latency']:.2f} ms"
                        )

                        print("各方向概率：")

                        for direction, probability in (
                            result["probabilities"].items()
                        ):

                            print(
                                f"{direction:8s}: "
                                f"{probability * 100:.2f}%"
                            )

                        print(
                            "累计API调用：",
                            agent.api_calls
                        )

                        print(
                            f"平均延迟："
                            f"{agent.get_average_latency():.2f} ms"
                        )

                        print(
                            "=================================="
                        )

                    else:

                        print("模型返回无效动作")

                        paused = True

                else:

                    print("JEV调用失败，自动暂停")

                    paused = True

                single_step = False

            else:

                print("已丢弃过期的JEV决策")

        # ==========================
        # 随机自动控制
        # ==========================

        if (
            mode == "RANDOM"
            and not paused
            and not ui.animating
            and status == "playing"
            and pending_direction is None
        ):

            if (
                current_time - last_random_time
                >= random_delay
            ):

                valid_moves = game.get_valid_moves()

                if valid_moves:

                    pending_direction = (
                        random.choice(valid_moves)
                    )

                    last_random_time = current_time

                else:

                    status = "game_over"

        # ==========================
        # JEV后台请求
        # ==========================

        if (
            agent is not None
            and (
                mode == "JEV"
                or (
                    mode == "STEP"
                    and single_step
                )
            )
            and not paused
            and not ui.animating
            and status == "playing"
            and future is None
            and pending_direction is None
        ):

            board = game.get_board()

            valid_moves = game.get_valid_moves()

            if valid_moves:

                print("\nJEV正在决策...")

                request_generation = generation

                request_board = board

                # 将API请求交给后台线程
                future = executor.submit(

                    agent.decide,

                    board,

                    valid_moves

                )

            else:

                status = "game_over"

        # ==========================
        # 统一执行移动
        # ==========================

        if (
            pending_direction is not None
            and not ui.animating
            and not paused
            and status == "playing"
        ):

            direction = pending_direction

            pending_direction = None

            # 保存移动前的棋盘
            old_board = game.get_board()

            # 模拟移动
            predicted_board, score_gain = (
                game.simulate_move(direction)
            )

            # 执行移动
            moved = game.move(direction)

            if moved:

                # 获取移动后的棋盘
                new_board = game.get_board()

                # 播放动画
                ui.start_animation(

                    old_board,

                    predicted_board,

                    new_board,

                    direction,

                    score_gain

                )

                print("\n控制模式：", mode)

                print("执行方向：", direction)

                print("本次得分：", score_gain)

                print("当前总分：", game.score)

                print("当前步数：", game.steps)

                print(
                    "最大数字：",
                    game.get_max_tile()
                )

                # 判断胜负
                if game.is_win():

                    status = "win"

                    print("\n游戏胜利！")

                elif game.is_game_over():

                    status = "game_over"

                    print("\n游戏结束！")

                if status != "playing":

                    if agent is not None:

                        agent.print_statistics()

            else:

                print("无效移动")

        # ==========================
        # 更新界面
        # ==========================

        ui.draw(game, status)

        # 覆盖原有的模式文字
        pygame.draw.rect(
            screen,
            (255, 255, 255),
            (575, 115, 190, 45)
        )

        if paused:

            mode_text = "PAUSED"

            mode_color = (220, 38, 38)

        elif (
            future is not None
            and request_generation == generation
            and mode in ("JEV", "STEP")
        ):

            mode_text = "THINKING..."

            mode_color = (124, 58, 237)

        elif mode == "JEV":

            mode_text = "JEV AUTO"

            mode_color = (22, 163, 74)

        elif mode == "RANDOM":

            mode_text = "RANDOM"

            mode_color = (234, 88, 12)

        elif mode == "STEP":

            mode_text = "JEV STEP"

            mode_color = (124, 58, 237)

        else:

            mode_text = "HUMAN MODE"

            mode_color = (8, 145, 178)

        ui.draw_text(

            mode_text,

            ui.label_font,

            mode_color,

            585,

            125

        )

        # 更新窗口标题
        pygame.display.set_caption(

            f"JEV Number Merge | "
            f"{mode_text} | "
            f"Score: {game.score} | "
            f"Steps: {game.steps}"

        )

        pygame.display.flip()

        clock.tick(60)

    # ==========================
    # 程序退出
    # ==========================

    pygame.quit()

    print("\n正在结束后台任务...")

    executor.shutdown(
        wait=True,
        cancel_futures=True
    )

    if agent is not None:

        agent.print_statistics()

        agent.close()

    print("程序已退出")


if __name__ == "__main__":

    main()