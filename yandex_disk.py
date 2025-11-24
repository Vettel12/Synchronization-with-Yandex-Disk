import requests
from datetime import datetime
from typing import Dict, Optional
from urllib.parse import quote


class YandexDiskClient:
    """Клиент для взаимодействия с Яндекс.Диском через публичное API.
    
    Инкапсулирует всю логику работы с API: получение списка файлов,
    загрузку и удаление файлов. Автоматически кодирует пути для корректной
    работы с именами файлов, содержащими пробелы, скобки и другие спецсимволы.
    """

    _API_BASE_URL = "https://cloud-api.yandex.net/v1/disk"

    def __init__(self, token: str, remote_dir: str) -> None:
        """Инициализирует клиент с токеном и путём к удалённой директории.

        Args:
            token (str): OAuth-токен для доступа к Яндекс.Диску.
            remote_dir (str): Путь к папке на Яндекс.Диске (например, "Sync").
        """
        self._token = token
        self._remote_dir = remote_dir.rstrip('/')
        self._headers = {
            'Authorization': f'OAuth {self._token}'
        }

    def _get_escaped_path(self, filename: Optional[str] = None) -> str:
        """Возвращает безопасно закодированный путь к ресурсу на Яндекс.Диске.

        Кодирует каждый компонент пути (папку и имя файла) с помощью URL-кодирования,
        но пропускает уже закодированные части (содержащие '%'), чтобы избежать
        двойного кодирования.

        Args:
            filename (Optional[str]): Имя файла. Если None — возвращается путь к папке.

        Returns:
            str: Закодированный путь, готовый к использованию в API.
        """
        if filename:
            path = f"{self._remote_dir}/{filename}"
        else:
            path = self._remote_dir

        parts = path.split('/')
        encoded_parts = []

        for part in parts:
            if '%' in part:
                encoded_parts.append(part)
            else:
                encoded_parts.append(quote(part))

        return '/'.join(encoded_parts)

    def get_remote_files(self) -> Dict[str, float]:
        """Получает список файлов в удалённой папке.

        Returns:
            Dict[str, float]: Словарь {имя_файла: время_изменения_в_UNIX_timestamp}.

        Raises:
            Exception: При ошибке HTTP-запроса или некорректном ответе API.
        """
        url = f"{self._API_BASE_URL}/resources"
        params = {
            'path': self._get_escaped_path(),
            'fields': '_embedded.items.name,_embedded.items.modified',
            'limit': 10000
        }

        response = requests.get(url, headers=self._headers, params=params)
        if response.status_code != 200:
            raise Exception(f"API error: {response.status_code} — {response.text}")

        data = response.json()
        if '_embedded' not in data or 'items' not in data['_embedded']:
            raise Exception("Неверный ответ API: отсутствует _embedded.items")

        remote_files = {}
        for item in data['_embedded']['items']:
            name = item['name']
            modified = item['modified']
            dt = datetime.fromisoformat(modified)
            ts = dt.timestamp()
            remote_files[name] = ts

        return remote_files

    def upload_file(self, local_path: str) -> None:
        """Загружает файл из локальной файловой системы на Яндекс.Диск.

        Если файл с таким именем уже существует — он будет перезаписан.

        Args:
            local_path (str): Полный путь к локальному файлу.

        Raises:
            Exception: При ошибке получения URL загрузки или самой загрузки.
        """
        filename = local_path.replace('\\', '/').split('/')[-1]
        disk_path = self._get_escaped_path(filename)

        url = f"{self._API_BASE_URL}/resources/upload"
        params = {
            'path': disk_path,
            'overwrite': 'true'
        }

        response = requests.get(url, headers=self._headers, params=params)
        if response.status_code not in (200, 409):
            raise Exception(f"Ошибка получения ссылки: {response.status_code} — {response.text}")

        try:
            upload_url = response.json()['href']
        except (KeyError, ValueError) as e:
            raise Exception(f"Не удалось получить ссылку для загрузки: {e}")

        with open(local_path, "rb") as f:
            upload_response = requests.put(upload_url, data=f)

        if upload_response.status_code != 201:
            raise Exception(
                f"Ошибка загрузки: {upload_response.status_code} — {upload_response.text}"
            )

    def delete_file(self, filename: str) -> None:
        """Удаляет файл из удалённой папки.

        Если файл уже отсутствует (404), операция считается успешной.

        Args:
            filename (str): Имя файла для удаления.

        Raises:
            Exception: При ошибке, отличной от 204 (успешно) и 404 (уже удалён).
        """
        disk_path = self._get_escaped_path(filename)

        url = f"{self._API_BASE_URL}/resources"
        params = {
            'path': disk_path,
            'permanently': 'false'
        }

        response = requests.delete(url, headers=self._headers, params=params)

        if response.status_code not in (204, 404):
            raise Exception(
                f"Ошибка удаления: {response.status_code} — {response.text}"
            )