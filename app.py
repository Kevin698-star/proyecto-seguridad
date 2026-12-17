import os
import datetime
import hashlib
import pyotp
from flask import Flask, request, redirect, session, jsonify

from pki_manager import generar_certificado_pki
from Web import BlockchainManager


# ==========================================
# 1. CONFIGURACIÓN INICIAL Y BASE DE DATOS SIMULADA
# ==========================================
app = Flask(__name__)
app.secret_key = os.urandom(24).hex()  # Llave aleatoria para manejar las sesiones de forma segura

# Base de datos en memoria para testing académico
# Guarda la contraseña y el secreto único de 32 caracteres para el MFA por usuario
USUARIOS_DB = {
    "admin@example.invalid": {
        "password_hash": __import__("os").environ["DEMO_PASSWORD"],  # En producción real, usar hashing con bcrypt
        "mfa_secret": pyotp.random_base32()  # Se genera una llave secreta aleatoria Base32
    }
}

# ==========================================
# 2. CAPA DE IDENTIDAD (PKI - GENERACIÓN DE CERTIFICADOS)
# ==========================================
# Importaciones requeridas para criptografía asimétrica X.509
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

def generar_certificado_pki(nombre_alumno, correo_alumno):
    """
    Simula una Autoridad Certificadora (CA) local emitiendo un certificado digital X.509.
    Genera llaves RSA y retorna el archivo codificado en bloques PEM.
    """
    # Generar la Clave Privada del Alumno (Criptografía Asimétrica RSA de 2048 bits)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    
    # Estructurar metadatos del certificado X.509
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, u"CO"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, u"Santander"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, u"Universidad de Seguridad"),
        x509.NameAttribute(NameOID.COMMON_NAME, nombre_alumno),
        x509.NameAttribute(NameOID.EMAIL_ADDRESS, correo_alumno),
    ])
    
    # Construcción del certificado válido por 1 año (365 días)
    certificado = x509.CertificateBuilder().subject_name(
        subject
    ).issuer_name(
        issuer
    ).public_key(
        private_key.public_key()
    ).serial_number(
        x509.random_serial_number()
    ).not_valid_before(
        datetime.datetime.utcnow()
    ).not_valid_after(
        datetime.datetime.utcnow() + datetime.timedelta(days=365)
    ).sign(private_key, hashes.SHA256())
    
    # Serializar el certificado a formato estándar PEM (texto plano legible)
    cert_pem = certificado.public_bytes(serialization.Encoding.PEM)
    
    # Guardar una copia física local del certificado generado
    nombre_archivo = f"certificado_{nombre_alumno.replace(' ', '_')}.pem"
    with open(nombre_archivo, "wb") as f:
        f.write(cert_pem)
        
    return cert_pem

# ==========================================
# 3. CAPA CORE (CONEXIÓN A LA BLOCKCHAIN CON WEB3)
# ==========================================
from web3 import Web3

# Conectar al nodo local o simulado de Blockchain (Cambiar por tu dirección de Ganache o Remix)
BLOCKCHAIN_PROVIDER = "HTTP://127.0.0.1:7545" 
w3 = Web3(Web3.HTTPProvider(BLOCKCHAIN_PROVIDER))

# REEMPLAZAR estas variables tras compilar y desplegar en Remix IDE / Ganache
CONTRATO_ADDRESS = "0xd9145CCE52D386f254917e481eB44e9943F39138" 

# Reemplazar por el array JSON real de la pestaña 'Compiler' en Remix
CONTRATO_ABI = [
	[
	{
		"inputs": [],
		"stateMutability": "nonpayable",
		"type": "constructor"
	},
	{
		"anonymous": False,
		"inputs": [
			{
				"indexed": True,
				"internalType": "bytes32",
				"name": "hashCertificado",
				"type": "bytes32"
			},
			{
				"indexed": False,
				"internalType": "string",
				"name": "nombreAlumno",
				"type": "string"
			},
			{
				"indexed": False,
				"internalType": "address",
				"name": "emisor",
				"type": "address"
			}
		],
		"name": "CertificadoRegistrado",
		"type": "event"
	},
	{
		"inputs": [
			{
				"internalType": "bytes32",
				"name": "_hashCertificado",
				"type": "bytes32"
			},
			{
				"internalType": "string",
				"name": "_nombreAlumno",
				"type": "string"
			}
		],
		"name": "registrarHashCertificado",
		"outputs": [],
		"stateMutability": "nonpayable",
		"type": "function"
	},
	{
		"inputs": [],
		"name": "administrador",
		"outputs": [
			{
				"internalType": "address",
				"name": "",
				"type": "address"
			}
		],
		"stateMutability": "view",
		"type": "function"
	},
	{
		"inputs": [
			{
				"internalType": "bytes32",
				"name": "",
				"type": "bytes32"
			}
		],
		"name": "certificados",
		"outputs": [
			{
				"internalType": "string",
				"name": "nombreAlumno",
				"type": "string"
			},
			{
				"internalType": "uint256",
				"name": "fechaRegistro",
				"type": "uint256"
			},
			{
				"internalType": "address",
				"name": "emisor",
				"type": "address"
			},
			{
				"internalType": "bool",
				"name": "existe",
				"type": "bool"
			}
		],
		"stateMutability": "view",
		"type": "function"
	},
	{
		"inputs": [
			{
				"internalType": "bytes32",
				"name": "_hashCertificado",
				"type": "bytes32"
			}
		],
		"name": "verificarCertificado",
		"outputs": [
			{
				"internalType": "bool",
				"name": "",
				"type": "bool"
			},
			{
				"internalType": "string",
				"name": "",
				"type": "string"
			},
			{
				"internalType": "uint256",
				"name": "",
				"type": "uint256"
			},
			{
				"internalType": "address",
				"name": "",
				"type": "address"
			}
		],
		"stateMutability": "view",
		"type": "function"
	}
]
]

# Intenta instanciar el contrato si hay conexión activa
try:
    if w3.is_connected():
        contrato_blockchain = w3.eth.contract(address=CONTRATO_ADDRESS, abi=CONTRATO_ABI)
    else:
        contrato_blockchain = None
except Exception:
    contrato_blockchain = None

# ==========================================
# 4. RUTAS DEL CONTROLADOR WEB (FLASK API)
# ==========================================

@app.route('/')
def home():
    return jsonify({
        "mensaje": "Servidor de Seguridad Unificado Activo",
        "rutas_disponibles": ["/login", "/verificar-mfa", "/emitir-certificado"]
    })

@app.route('/login', methods=['POST'])
def login():
    """
    Primer Factor de Autenticación: Valida usuario y contraseña tradicionales.
    """
    email = request.form.get('email')
    password = request.form.get('password')
    
    usuario = USUARIOS_DB.get(email)
    if usuario and usuario['password_hash'] == password:
        # Estado de pre-autenticación completado. Se requiere el segundo factor.
        session['pre_auth_email'] = email
        return jsonify({
            "estado": "Primer factor aprobado", 
            "mensaje": "Por favor, proceda a la verificación del token MFA en /verificar-mfa"
        }), 200
    
    return jsonify({"error": "Credenciales inválidas"}), 401

@app.route('/verificar-mfa', methods=['POST'])
def verificar_mfa():
    """
    Segundo Factor de Autenticación: Valida el código TOTP de 6 dígitos del celular.
    """
    email = session.get('pre_auth_email')
    if not email:
        return jsonify({"error": "Debe iniciar sesión primero en /login"}), 403
        
    token = request.form.get('token')
    usuario = USUARIOS_DB.get(email)
    
    # Inicializar el objeto TOTP con el secreto guardado en la base de datos simulada
    totp = pyotp.TOTP(usuario['mfa_secret'])
    
    if totp.verify(token):
        # Autenticación multifactor exitosa. Se otorga acceso total de sesión.
        session['user_email'] = email
        session.pop('pre_auth_email', None) # Limpiar variable temporal
        return jsonify({"estado": "MFA Verificado", "mensaje": "Bienvenido al sistema seguro"}), 200
        
    return jsonify({"error": "Token MFA incorrecto o expirado"}), 401

@app.route('/emitir-certificado', methods=['POST'])
def emitir_certificado():
    """
    Acción Protegida: Genera el certificado físico (PKI) y registra su huella digital en Blockchain.
    """
    # Control de Acceso perimetral obligatorio
    if 'user_email' not in session:
        return jsonify({"error": "Acceso denegado. Requiere autenticación MFA activa."}), 401
        
    nombre_alumno = request.form.get('nombre')
    correo_alumno = request.form.get('correo')
    
    if not nombre_alumno or not correo_alumno:
        return jsonify({"error": "Faltan parámetros requeridos (nombre, correo)"}), 400
        
    try:
        # FASE PKI: Generar binario del certificado digital X.509
        certificado_pem = generar_certificado_pki(nombre_alumno, correo_alumno)
        
        # FASE CRIPTOGRAFÍA: Calcular el hash SHA-256 único de este archivo
        hash_certificado = hashlib.sha256(certificado_pem).hexdigest()
        hash_bytes32 = w3.to_bytes(hexstr=hash_certificado)
        
        # FASE BLOCKCHAIN: Interacción directa con el Smart Contract de Solidity
        if not w3.is_connected() or contrato_blockchain is None:
            return jsonify({
                "estado": "Advertencia",
                "archivo_pki": "Certificado PEM creado localmente",
                "hash_local": hash_certificado,
                "blockchain": "Error: Nodo Blockchain no detectado. Transacción cancelada."
            }), 500
            
        cuenta_admin = w3.eth.accounts[0]  # Usa la primera cuenta por defecto de Ganache/Remix
        
        # Enviar transacción para guardar el hash de manera inmutable
        tx_hash = contrato_blockchain.functions.registrarHashCertificado(
            hash_bytes32, 
            nombre_alumno
        ).transact({'from': cuenta_admin})
        
        # Esperar a que la red minile/confirme el bloque
        tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        
        return jsonify({
            "estado": "Éxito Absoluto",
            "mensaje": "Certificado protegido e inmutable",
            "alumno": nombre_alumno,
            "sha256_hash": hash_certificado,
            "blockchain_bloque": tx_receipt.blockNumber,
            "transaccion_tx": tx_hash.hex()
        }), 200
        
    except Exception as e:
        return jsonify({"error": f"Fallo interno en el proceso: {str(e)}"}), 500

# ==========================================
# 5. INICIALIZADOR AUTOMÁTICO DE ENTORNO MFA
# ==========================================
if __name__ == '__main__':
    # Configurar de antemano el código QR/URI para la cuenta de pruebas académica
    usuario_test = "admin@example.invalid"
    secreto_test = USUARIOS_DB[usuario_test]["mfa_secret"]
    totp_config = pyotp.TOTP(secreto_test)
    
    # Generar la URI oficial que leen aplicaciones como Google Authenticator o Authy
    uri_totp = totp_config.provisioning_uri(name=usuario_test, issuer_name="Universidad-Core-Seguridad")
    
    print("\n" + "="*70)
    print(" CONFIGURACIÓN AUTOMÁTICA DE TU DISPOSITIVO MÓVIL (MFA)")
    print("="*70)
    print(f"Usuario de pruebas: {usuario_test}")

    print("\nCopia y pega la siguiente URI en un generador de códigos QR online:")
    print(f"\033[94m{uri_totp}\033[0m")
    print("="*70 + "\n")
    
    # Inicia el servidor Flask en el puerto local 5000 para pruebas de Wireshark/Postman
    app.run(debug=True, port=5000)