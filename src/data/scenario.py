import numpy as np
from typing import Any

class Scenario:

    def __init__(self, config: dict[str, Any]):
        videos = config["scenario"]["videos"]
        self.click_counts = np.array(list(map(lambda x: x["clicks"], videos)))
        self.video_counts = np.array(list(map(lambda x: x["amount"], videos)))

