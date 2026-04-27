from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtGui import QIcon
from qgis.core import Qgis, QgsApplication, QgsProject, QgsFeature
import os


class CemeteryToolsPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.provider = None

    def initProcessing(self):
        from .provider import CemeteryToolsProvider
        self.provider = CemeteryToolsProvider()
        QgsApplication.processingRegistry().addProvider(self.provider)

    def initGui(self):
        self.initProcessing()

    def unload(self):
        if self.provider:
            QgsApplication.processingRegistry().removeProvider(self.provider)
            self.provider = None

    def icon(self):
        return QIcon(os.path.join(os.path.dirname(__file__), "icon.svg"))


def classFactory(iface):
    return CemeteryToolsPlugin(iface)