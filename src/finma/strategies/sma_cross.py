"""Long when the fast simple moving average is above the slow one, else flat."""

from collections import deque

from finma.trading import Bar


class Strategy:
    def __init__(self, fast: int = 10, slow: int = 30) -> None:
        if not 0 < fast < slow:
            raise ValueError("need 0 < fast < slow")
        self.fast = fast
        self.closes: deque[float] = deque(maxlen=slow)

    def on_bar(self, bar: Bar) -> float:
        self.closes.append(bar.close)
        if len(self.closes) < (self.closes.maxlen or 0):
            return 0.0
        fast = sum(list(self.closes)[-self.fast :]) / self.fast
        slow = sum(self.closes) / len(self.closes)
        return 1.0 if fast > slow else 0.0
