from flask import Flask, request, jsonify
from flask_cors import CORS
import uuid
import json
from datetime import datetime
from firebase_config import db, bucket
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
CORS(app)  # Habilita CORS para todas as rotas

# Configurações
ALLOWED_EXTENSIONS = {'zip'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/api/upload', methods=['POST'])
def upload_karaoke():
    try:
        # Verifica se o arquivo foi enviado
        if 'file' not in request.files:
            return jsonify({'error': 'Nenhum arquivo enviado'}), 400
        
        file = request.files['file']
        
        # Verifica se o arquivo tem um nome
        if file.filename == '':
            return jsonify({'error': 'Nome de arquivo vazio'}), 400
        
        # Verifica se é um arquivo ZIP
        if not allowed_file(file.filename):
            return jsonify({'error': 'Tipo de arquivo não permitido. Apenas arquivos ZIP são aceitos.'}), 400
        
        # Verifica o tamanho do arquivo
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > MAX_FILE_SIZE:
            return jsonify({'error': f'Arquivo muito grande. Tamanho máximo permitido: {MAX_FILE_SIZE//1024//1024}MB'}), 400
        
        # Gera um ID único para o karaoke
        karaoke_id = str(uuid.uuid4())
        
        # Nome seguro para o arquivo
        filename = secure_filename(file.filename)
        storage_filename = f"karaokes/{karaoke_id}/{filename}"
        
        # Faz upload do arquivo para o Firebase Storage
        blob = bucket.blob(storage_filename)
        blob.upload_from_string(
            file.read(),
            content_type=file.content_type
        )
        
        # Torna o arquivo público (opcional)
        blob.make_public()
        
        # Extrai informações do formulário (se fornecidas)
        title = request.form.get('title', 'Unknown Title')
        artist = request.form.get('artist', 'Unknown Artist')
        
        # Cria documento no Firestore
        karaoke_data = {
            'id': karaoke_id,
            'title': title,
            'artist': artist,
            'filename': filename,
            'storage_path': storage_filename,
            'download_url': blob.public_url,
            'created_at': datetime.now().isoformat(),
            'size': file_size
        }
        
        # Salva no Firestore
        db.collection('karaokes').document(karaoke_id).set(karaoke_data)
        
        return jsonify({
            'message': 'Upload realizado com sucesso',
            'karaoke_id': karaoke_id,
            'data': karaoke_data
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro no upload: {str(e)}'}), 500

@app.route('/api/karaokes', methods=['GET'])
def get_karaokes():
    try:
        # Obtém parâmetros de paginação
        limit = int(request.args.get('limit', 10))
        page = int(request.args.get('page', 1))
        
        # Calcula o offset
        offset = (page - 1) * limit
        
        # Consulta o Firestore
        karaokes_ref = db.collection('karaokes')
        karaokes = karaokes_ref.order_by('created_at', direction='DESCENDING').limit(limit).offset(offset).stream()
        
        # Converte para lista
        karaokes_list = []
        for doc in karaokes:
            karaoke_data = doc.to_dict()
            # Converte objetos não serializáveis
            if 'created_at' in karaoke_data and hasattr(karaoke_data['created_at'], 'isoformat'):
                karaoke_data['created_at'] = karaoke_data['created_at'].isoformat()
            karaokes_list.append(karaoke_data)
        
        return jsonify({
            'karaokes': karaokes_list,
            'page': page,
            'limit': limit
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro ao buscar karaokes: {str(e)}'}), 500

@app.route('/api/karaokes/<karaoke_id>', methods=['GET'])
def get_karaoke(karaoke_id):
    try:
        # Busca o karaoke no Firestore
        doc_ref = db.collection('karaokes').document(karaoke_id)
        doc = doc_ref.get()
        
        if doc.exists:
            karaoke_data = doc.to_dict()
            # Converte objetos não serializáveis
            if 'created_at' in karaoke_data and hasattr(karaoke_data['created_at'], 'isoformat'):
                karaoke_data['created_at'] = karaoke_data['created_at'].isoformat()
            return jsonify(karaoke_data), 200
        else:
            return jsonify({'error': 'Karaoke não encontrado'}), 404
            
    except Exception as e:
        return jsonify({'error': f'Erro ao buscar karaoke: {str(e)}'}), 500

@app.route('/api/karaokes/<karaoke_id>', methods=['DELETE'])
def delete_karaoke(karaoke_id):
    try:
        # Busca o karaoke no Firestore
        doc_ref = db.collection('karaokes').document(karaoke_id)
        doc = doc_ref.get()
        
        if not doc.exists:
            return jsonify({'error': 'Karaoke não encontrado'}), 404
        
        karaoke_data = doc.to_dict()
        
        # Deleta o arquivo do Storage
        blob = bucket.blob(karaoke_data['storage_path'])
        blob.delete()
        
        # Deleta o documento do Firestore
        doc_ref.delete()
        
        return jsonify({'message': 'Karaoke deletado com sucesso'}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro ao deletar karaoke: {str(e)}'}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'OK', 'message': 'Karaoke API está funcionando'}), 200

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)