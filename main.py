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


def get_cat_image(text: str) -> bytes:
    """Возвращает содержимое картинки с котом и заданным текстом."""
    url = CAT_URL + quote(text)  # кодируем текст для URL (пробелы, спецсимволы)
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    if not response.content:
        raise RuntimeError('Cataas вернул пустой ответ')
    logger.info('Картинка получена, размер %s байт', len(response.content))
    return response.content


def safe_filename(text: str) -> str:
    """Очищает текст от символов, запрещённых в именах файлов Я.Диска."""
    cleaned = text.strip()
    cleaned = cleaned.replace(' ', '_')
    return cleaned + '.jpg'


class YandexDisk:
    """Клиент REST API Яндекс.Диска."""

    def __init__(self, token: str):
        self.headers = {'Authorization': f'OAuth {token}'}

    def create_folder(self, folder_name: str) -> None:
        response = requests.put(
            YANDEX_BASE_URL,
            headers=self.headers,
            params={'path': folder_name},
        )
        # 409 означает, что папка уже существует — это не ошибка
        if response.status_code not in (201, 409):
            response.raise_for_status()
        logger.info('Папка "%s" готова', folder_name)

    def upload_file(self, folder_name: str, file_name: str, content: bytes) -> None:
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


def save_result(file_name: str, size: int, result_file: str = 'result.json') -> None:
    """Дописывает информацию о загруженном файле в json-файл."""
    results = []
    if os.path.exists(result_file):
        with open(result_file, 'r', encoding='utf-8') as file:
            results = json.load(file)

    results.append({
        'file_name': file_name,
        'size': size,
    })
    with open(result_file, 'w', encoding='utf-8') as file:
        json.dump(results, file, ensure_ascii=False, indent=2)
    logger.info('Информация сохранена в %s', result_file)


def main() -> None:
    load_dotenv()
    yandex_token = os.getenv('TOKEN_YANDEX_DISK')
    group_name = os.getenv('NAME_GROUP')

    if not yandex_token or not group_name:
        raise RuntimeError(
            'Заполните файл .env: переменные TOKEN_YANDEX_DISK и NAME_GROUP'
        )

    text = input('Введите текст для картинки: ').strip()
    if not text:
        raise ValueError('Текст не может быть пустым')

    image_content = get_cat_image(text)
    file_name = safe_filename(text)

    disk = YandexDisk(yandex_token)
    disk.create_folder(group_name)
    disk.upload_file(group_name, file_name, image_content)

    save_result(file_name, len(image_content))


if __name__ == '__main__':
    main()

