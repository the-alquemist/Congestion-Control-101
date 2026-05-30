import CongestionControl as cc


def initialization_test(congestion_controler: cc.CongestionControl, MSS: int) -> None:
    if (
        congestion_controler.get_cwnd() == MSS
        and congestion_controler.get_MSS_in_cwnd() == 1
        and congestion_controler.get_ssthresh() is None
        and congestion_controler.is_state_slow_start()
    ):
        print("Initial test passed")
    else:
        print("Initial test failed")


def ack_test(congestion_controler: cc.CongestionControl, MSS: int) -> None:
    for _ in range(3):
        for _ in range(congestion_controler.get_MSS_in_cwnd()):
            congestion_controler.event_ack_received()

    if (
        congestion_controler.get_cwnd() == 8 * MSS
        and congestion_controler.get_MSS_in_cwnd() == 8
    ):
        print("ACK test passed")
    else:
        print("ACK test failed")


def timeout_test(congestion_controler: cc.CongestionControl, MSS: int) -> None:
    congestion_controler.event_timeout()
    if (
        congestion_controler.get_cwnd() == MSS
        and congestion_controler.get_MSS_in_cwnd() == 1
        and congestion_controler.is_state_slow_start()
        and congestion_controler.get_ssthresh() == 4 * MSS
    ):
        print("Timeout test passed")
    else:
        print("Timeout test failed")


def ssthresh_test(congestion_controler: cc.CongestionControl, MSS: int) -> None:
    for _ in range(3):
        for _ in range(congestion_controler.get_MSS_in_cwnd()):
            congestion_controler.event_ack_received()

    if (
        congestion_controler.is_state_congestion_avoidance()
        and congestion_controler.get_cwnd() == 5 * MSS
        and congestion_controler.get_MSS_in_cwnd() == 5
    ):
        print("ssthresh test passed")
    else:
        print("ssthresh test failed")


def timeout_in_congestion_avoidance_test(
    congestion_controler: cc.CongestionControl, MSS: int
) -> None:
    congestion_controler.event_timeout()
    if (
        congestion_controler.is_state_slow_start()
        and congestion_controler.get_cwnd() == MSS
        and congestion_controler.get_MSS_in_cwnd() == 1
        and congestion_controler.get_ssthresh() == int(5 / 2 * MSS)
    ):
        print("Timeout test 2 passed")
    else:
        print("Timeout test 2 failed")


def congestion_control_object_test(MSS: int) -> None:
    congestion_controler = cc.CongestionControl(MSS)
    initialization_test(congestion_controler, MSS)
    ack_test(congestion_controler, MSS)
    timeout_test(congestion_controler, MSS)
    ssthresh_test(congestion_controler, MSS)
    timeout_in_congestion_avoidance_test(congestion_controler, MSS)


if __name__ == "__main__":
    for mss in (4, 7, 8, 16):
        print(f"\n--- MSS={mss} ---")
        congestion_control_object_test(mss)
