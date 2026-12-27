import requests
import os
import json
import logging
from urllib.parse import quote
from dotenv import load_dotenv


CAT_URL = 'https://cataas.com/cat/says/'
YANDEX_BASE_URL = 'https://cloud-api.yandex.net/v1/disk/resources'
YANDEX_UPLOAD_URL = 'https://cloud-api.yandex.net/v1/disk/resources/upload'

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)


class CatAPIClient:
    """Клиент API cataas.com: получение картинки с котом и текстом."""

    def __init__(self, base_url: str = CAT_URL, timeout: int = 10):
        self.base_url = base_url
        self.timeout = timeout

    def get_cat_image(self, text: str) -> bytes:
        """Возвращает содержимое картинки с котом и заданным текстом."""
        url = self.base_url + quote(text)
        response = requests.get(url, timeout=self.timeout)
        response.raise_for_status()
        if not response.content:
            raise RuntimeError('Cataas вернул пустой ответ')
        logger.info('Картинка получена, размер %s байт', len(response.content))
        return response.content

    @staticmethod
    def build_file_name(text: str) -> str:
        """Формирует имя файла из текста, убирая запрещённые символы."""
        cleaned = text.strip().replace(' ', '_')
        return cleaned + '.jpg'


class YandexDisk:
    """Клиент REST API Яндекс.Диска: папки и загрузка файлов."""

    def __init__(self, token: str):
        self.headers = {'Authorization': f'OAuth {token}'}

    def create_folder(self, folder_name: str) -> None:
        response = requests.put(
            YANDEX_BASE_URL,
            headers=self.headers,
            params={'path': folder_name},
        )
        # 409 — папка уже существует, это нормальный исход
        if response.status_code not in (201, 409):
            response.raise_for_status()
        logger.info('Папка "%s" готова', folder_name)

    def upload_file(
            self, folder_name: str, file_name: str, content: bytes,
    ) -> None:
        """Получает ссылку для загрузки и отправляет файл на Диск."""
        params = {
            'path': f'{folder_name}/{file_name}',
            'overwrite': 'false',
        }
        response = requests.get(
            YANDEX_UPLOAD_URL, headers=self.headers, params=params,
        )
        response.raise_for_status()
        upload_href = response.json()['href']

        upload_response = requests.put(upload_href, data=content)
        upload_response.raise_for_status()
        logger.info('Файл "%s" загружен в папку "%s"', file_name, folder_name)


class CatPhotoBackup:
    """Оркестратор: объединяет CatAPIClient и YandexDisk в один сценарий."""

    def __init__(self, cat_client: CatAPIClient, disk: YandexDisk, result_file: str = 'result.json'):
        self.cat_client = cat_client
        self.disk = disk
        self.result_file = result_file

    def _save_result(self, file_name: str, size: int) -> None:
        """Сохраняет информацию о загруженном файле в JSON."""
        results = []
        if os.path.exists(self.result_file):
            with open(self.result_file, 'r', encoding='utf-8') as file:
                results = json.load(file)

        results.append({'file_name': file_name, 'size': size})
        with open(self.result_file, 'w', encoding='utf-8') as file:
            json.dump(results, file, ensure_ascii=False, indent=2)
        logger.info('Информация сохранена в %s', self.result_file)

    def run(self, text: str, folder_name: str) -> None:
        if not text:
            raise ValueError('Текст не может быть пустым')

        file_name = self.cat_client.build_file_name(text)
        image_content = self.cat_client.get_cat_image(text)

        self.disk.create_folder(folder_name)
        self.disk.upload_file(folder_name, file_name, image_content)
        self._save_result(file_name, len(image_content))


def main() -> None:
    load_dotenv()
    yandex_token = os.getenv('TOKEN_YANDEX_DISK')
    group_name = os.getenv('NAME_GROUP')

    if not yandex_token or not group_name:
        raise RuntimeError(
            'Заполните файл .env: переменные TOKEN_YANDEX_DISK и NAME_GROUP'
        )

    text = input('Введите текст для картинки: ').strip()

    cat_client = CatAPIClient()
    disk = YandexDisk(yandex_token)
    backup = CatPhotoBackup(cat_client, disk, result_file='result.json')
    backup.run(text, group_name)


if __name__ == '__main__':
    main()