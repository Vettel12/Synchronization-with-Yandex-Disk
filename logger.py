import logging
import os
from typing import Any


def setup_logger(log_file_path: str) -> logging.Logger:
    """Настраивает и возвращает логгер для синхронизации файлов.

    Логгер записывает сообщения одновременно в файл и в консоль.
    Автоматически создаёт директорию для файла лога, если она не существует.

    Args:
        log_file_path (str): Путь к файлу лога (например, 'logs/sync.log').

    Returns:
        logging.Logger: Настроенный экземпляр логгера с уровнем INFO.

    Examples:
        >>> logger = setup_logger("sync.log")
        >>> logger.info("Сервис запущен")
    """
    log_dir = os.path.dirname(log_file_path)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger("FileSync")
    logger.setLevel(logging.INFO)

    # Избегаем дублирования обработчиков при повторном вызове
    if logger.hasHandlers():
        logger.handlers.clear()

    formatter = logging.Formatter(
        fmt='[%(asctime)s] %(levelname)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    file_handler = logging.FileHandler(log_file_path, encoding='utf-8')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger