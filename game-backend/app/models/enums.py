import enum


class CardCategory(str, enum.Enum):
    APT_TARGETS = "APT_TARGETS"
    APT_TOOLS = "APT_TOOLS"
    EVENT = "EVENT"
    MANAGEMENT = "MANAGEMENT"
    DEFENSE = "DEFENSE"
    INSIDER = "INSIDER"
    TOOL = "TOOL"
    BUG = "BUG"
    CYREM_TRAINING = "CYREM_TRAINING"
    PLACEHOLDER = "PLACEHOLDER"


class ToolClass(str, enum.Enum):
    RECON = "RECON"
    LATERAL = "LATERAL"
    IMPACT = "IMPACT"


class GamePhase(str, enum.Enum):
    SETUP = "SETUP"
    BUDGET = "BUDGET"
    SHOP = "SHOP"
    ACTION = "ACTION"
    CLEANUP = "CLEANUP"
    GAME_OVER = "GAME_OVER"


class PlayerRole(str, enum.Enum):
    SOC = "SOC"
    APT = "APT"
    GM = "GM"
    CYREM = "CYREM"


class RoomStatus(str, enum.Enum):
    LOBBY = "LOBBY"
    IN_GAME = "IN_GAME"
    FINISHED = "FINISHED"
