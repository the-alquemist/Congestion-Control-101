"""
Author Declaration

Code Author: Lady Esquivel

Acknowledgements:
- Guidance/Assistance: Ivana Bachmann
- Other contributors: Joaquín Acosta
- AI was used for code optimization and debugging, core logic and structure were designed by the author.

This applies for all code in this repository unless otherwise stated.
"""


class CongestionControl:
    SLOW_START = "slow_start"
    CONGESTION_AVOIDANCE = "congestion_avoidance"

    def __init__(self, MSS: int) -> None:
        self.current_state = self.SLOW_START
        self.MSS = MSS
        self.cwnd = MSS
        self.ssthresh: int | None = None
        self.DEBUG = False

    def get_cwnd(self) -> int:
        return int(self.cwnd)

    def get_MSS_in_cwnd(self) -> int:
        return int(self.cwnd) // self.MSS

    def event_ack_received(self) -> None:
        if self.current_state == self.SLOW_START:
            self.cwnd += self.MSS
            if self.DEBUG:
                print("Ack received... Window size: ", self.get_MSS_in_cwnd())
        elif self.current_state == self.CONGESTION_AVOIDANCE:
            mss_in_cwnd = self.get_MSS_in_cwnd()
            if mss_in_cwnd > 0:
                self.cwnd += self.MSS / mss_in_cwnd
            if self.DEBUG:
                print("Ack received... Window size: ", self.get_MSS_in_cwnd())

        if self.ssthresh is not None and self.cwnd >= self.ssthresh:
            self.current_state = self.CONGESTION_AVOIDANCE
            if self.DEBUG:
                print(
                    "Changed to Congestion avoidance... Window size: ",
                    self.get_MSS_in_cwnd(),
                )

    def event_timeout(self) -> None:
        if self.current_state == self.SLOW_START:
            self.ssthresh = self.cwnd // 2
            self.cwnd = self.MSS
            if self.DEBUG:
                print("Timeout... Window size: ", self.get_MSS_in_cwnd())
        elif self.current_state == self.CONGESTION_AVOIDANCE:
            self.current_state = self.SLOW_START
            self.ssthresh = self.cwnd // 2
            self.cwnd = self.MSS
            if self.DEBUG:
                print(
                    "Changed to Slow Start...\nTimeout... Window size: ",
                    self.get_MSS_in_cwnd(),
                )

    def is_state_slow_start(self) -> bool:
        return self.current_state == self.SLOW_START

    def is_state_congestion_avoidance(self) -> bool:
        return self.current_state == self.CONGESTION_AVOIDANCE

    def get_ssthresh(self) -> int | None:
        return self.ssthresh
