import firebase_admin
from firebase_admin import credentials, firestore, storage
import os
from dotenv import load_dotenv

load_dotenv()

def initialize_firebase():
    try:
        if not firebase_admin._apps:
            # Use o arquivo JSON baixado
            cred = credentials.Certificate('serviceAccountKey.json')
            
            firebase_admin.initialize_app(cred, {
                'storageBucket': os.getenv('FIREBASE_STORAGE_BUCKET')
            })
        
        return firestore.client(), storage.bucket()
    except Exception as e:
        print(f"Error initializing Firebase: {e}")
        return None, None

db, bucket = initialize_firebase()