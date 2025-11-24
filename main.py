import os
import time
from typing import Dict, Any

from dotenv import dotenv_values

from yandex_disk import YandexDiskClient
from logger import setup_logger


def load_config() -> Dict[str, Any]:
    """Загружает и проверяет конфигурацию из файла .env.

    Проверяет наличие и непустоту всех обязательных переменных окружения.
    Завершает программу с кодом 1 при ошибке.

    Returns:
        Dict[str, Any]: Словарь с переменными из .env.

    Raises:
        SystemExit: Если отсутствует или пуста хотя бы одна обязательная переменная.
    """
    config = dotenv_values(".env")
    required_keys = ["YANDEX_DISK_TOKEN", "LOCAL_DIR", "REMOTE_DIR", "SYNC_INTERVAL", "LOG_FILE"]

    for key in required_keys:
        if key not in config or not config[key].strip():
            print(f"Ошибка: отсутствует или пустая переменная {key} в .env")
            exit(1)

    return config


def sync_files(client: YandexDiskClient, local_dir: str, logger: Any) -> None:
    """Выполняет однократную синхронизацию файлов между локальной папкой и Яндекс.Диском.

    Сравнивает файлы по имени, времени изменения и размеру. Удаляет отсутствующие
    в локальной директории файлы из облака, загружает новые и обновляет изменённые.

    Args:
        client (YandexDiskClient): Клиент для взаимодействия с Яндекс.Диском.
        local_dir (str): Путь к локальной директории для синхронизации.
        logger (logging.Logger): Настроенный логгер.
    """
    try:
        remote_files = client.get_remote_files()
    except Exception as e:
        logger.error(f"Не удалось получить список файлов с диска: {e}")
        return

    try:
        local_files = os.listdir(local_dir)
    except Exception as e:
        logger.error(f"Не удалось прочитать локальную директорию {local_dir}: {e}")
        return

    # Удаление файлов, отсутствующих локально
    for filename in remote_files:
        if filename not in local_files:
            try:
                client.delete_file(filename)
                logger.info(f"Удалено из облака: {filename}")
            except Exception as e:
                logger.error(f"Ошибка удаления {filename}: {e}")

    # Проверка локальных файлов
    for filename in local_files:
        # Пропускаем скрытые файлы и директории
        if filename.startswith(".") or os.path.isdir(os.path.join(local_dir, filename)):
            continue

        local_path = os.path.join(local_dir, filename)

        try:
            local_mtime = os.path.getmtime(local_path)
            local_size = os.path.getsize(local_path)
        except OSError as e:
            logger.warning(f"Не удалось получить метаданные {local_path}: {e}")
            continue

        if filename not in remote_files:
            try:
                client.upload_file(local_path)
                logger.info(f"Загружено (новый): {filename}")
            except Exception as e:
                logger.error(f"Ошибка загрузки {filename}: {e}")
        else:
            remote_mtime = remote_files[filename]
            if local_mtime > remote_mtime:
                try:
                    client.upload_file(local_path)
                    logger.info(f"Обновлено: {filename}")
                except Exception as e:
                    logger.error(f"Ошибка обновления {filename}: {e}")
            else:
                logger.debug(f"Файл не изменился, пропуск: {filename}")


def main() -> None:
    """Запускает сервис синхронизации файлов с Яндекс.Диском.

    Последовательность:
    1. Загрузка конфигурации из .env.
    2. Настройка логгера.
    3. Инициализация клиента API.
    4. Проверка существования удалённой папки.
    5. Запуск бесконечного цикла синхронизации с заданным интервалом.
    """
    config = load_config()
    logger = setup_logger(config["LOG_FILE"])

    try:
        client = YandexDiskClient(
            token=config["YANDEX_DISK_TOKEN"],
            remote_dir=config["REMOTE_DIR"]
        )

        # Проверка доступности удалённой папки
        try:
            client.get_remote_files()
            logger.info(f"Папка '{config['REMOTE_DIR']}' существует на Яндекс.Диске")
        except Exception as e:
            logger.error(f"Папка '{config['REMOTE_DIR']}' не существует или недоступна: {e}")
            logger.error("Создайте папку вручную на Яндекс.Диске или проверьте правильность пути в .env")
            exit(1)

        logger.info("Сервис синхронизации запущен")
        logger.info(f"Локальная директория: {config['LOCAL_DIR']}")
        logger.info(f"Удалённая директория: {config['REMOTE_DIR']}")
        logger.info(f"Интервал синхронизации: {config['SYNC_INTERVAL']} секунд")

        try:
            while True:
                sync_files(client, config["LOCAL_DIR"], logger)
                time.sleep(int(config["SYNC_INTERVAL"]))
        except KeyboardInterrupt:
            logger.info("Сервис остановлен пользователем")

    except Exception as e:
        logger.critical(f"Критическая ошибка при запуске сервиса: {e}")
        exit(1)


if __name__ == "__main__":
    main()