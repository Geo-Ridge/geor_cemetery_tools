from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtGui import QIcon
from qgis.core import QgsProcessingProvider


class CemeteryToolsProvider(QgsProcessingProvider):

    def __init__(self, iface=None):
        super().__init__()
        self.iface = iface

    def loadAlgorithms(self):
        from .algos.assignblocks import AssignBlockIdsAlgorithm
        from .algos.assignlots import AssignLotIdsAlgorithm
        self.addAlgorithm(AssignBlockIdsAlgorithm())
        self.addAlgorithm(AssignLotIdsAlgorithm())

    def id(self):
        return "cemeterytools"

    def name(self):
        return QCoreApplication.translate("CemeteryToolsProvider", "Cemetery Tools")

    def icon(self):
        import os
        icon_path = os.path.join(os.path.dirname(__file__), "icon.svg")
        return QIcon(icon_path)

    def longName(self):
        return self.name()

    def version(self):
        return "1.0.0"

    def supportsNonFileBasedOutput(self):
        return False


def classFactory(iface):
    return CemeteryToolsProvider(iface)