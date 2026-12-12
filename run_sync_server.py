"""Entry point REST API BGAP POS v2.

API v2 menggunakan login user dan token unik per perangkat. BGAP_SYNC_API_TOKEN
hanya dibutuhkan jika endpoint legacy API v1 masih akan digunakan. Jalankan di
belakang HTTPS reverse proxy/WSGI server untuk deployment produksi.
"""
import os
from src.sync_api import create_app

if __name__ == '__main__':
    if not os.environ.get('BGAP_SYNC_API_TOKEN'):
        print('Info: API v1 legacy dinonaktifkan (BGAP_SYNC_API_TOKEN tidak diatur); API v2 login tetap aktif.')
    create_app().run(host=os.environ.get('BGAP_SYNC_HOST','127.0.0.1'),
                     port=int(os.environ.get('BGAP_SYNC_PORT','8765')), debug=False, threaded=False)
