"""The robot's code. Each lesson adds to it."""

from pykit.loggedrobot import LoggedRobot
from pykit.logger import Logger
from pykit.networktables.nt4Publisher import NT4Publisher
from pykit.wpilog.wpilogwriter import WPILOGWriter


class Robot(LoggedRobot):
    def __init__(self) -> None:
        super().__init__()
        # The log goes to a file in the folder `pyLogs`, and live to AdvantageScope.
        Logger.addDataReciever(WPILOGWriter())
        Logger.addDataReciever(NT4Publisher())
        Logger.start()
