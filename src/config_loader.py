import json
from pathlib import Path
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


class ConfigLoader:
    """
    Clase Singleton (opcionalmente) o estática para cargar y validar la configuración del proyecto.
    """

    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self.config: Dict[str, Any] = {}
        self._load_config()

    def _load_config(self):
        if not self.config_path.exists():
            raise FileNotFoundError(f"No se encontró el archivo de configuración: {self.config_path}")

        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
            logger.info(f"Configuración cargada desde {self.config_path}")
        except json.JSONDecodeError as e:
            logger.error(f"Error de sintaxis en config.json: {e}")
            raise

    def get_layer_name(self, key: str) -> str:
        """Recupera el nombre de una capa desde la configuración."""
        return self.config['project_settings']['layer_names'].get(key)

    def get_room_definitions(self) -> Dict[str, Any]:
        """Recupera las definiciones de habitaciones (keywords, triggers)."""
        return self.config['room_definitions']

    def get_spacing_rules(self) -> Dict[str, Any]:
        return self.config['spacing_rules']