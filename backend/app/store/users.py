"""People, their settings and secrets, and the connect flows' one-use login states.

Settings (AI, posting hours, schedules, switches, link-page profile) are map fields on users/{uid}
under "settings". Secrets and tokens live in users/{uid}/private/{name}, which the API never returns.
"""

import time

from google.api_core.exceptions import AlreadyExists
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from app.store.base import Db, decode, encode

DEFAULT_DRAFTS_PER_DAY = 5
# A new person starts with the Shopee affiliate program's categories, two concrete searches each: specific
# products find better offers than a category name, and two keep the daily search near 100 Shopee calls (16 × 2 × up to 3 pages).
DEFAULT_NICHES = [
    ("Acessórios de Moda", ["bolsa feminina", "óculos de sol"]),
    ("Eletrodomésticos", ["air fryer", "aspirador de pó"]),
    ("Celulares e Dispositivos", ["fone bluetooth", "carregador turbo"]),
    ("Viagens e Bagagens", ["mala de viagem", "organizador de mala"]),
    ("Relógios", ["smartwatch", "relógio masculino"]),
    ("Animais Domésticos", ["cama pet", "brinquedo para cachorro"]),
    ("Jogos e Consoles", ["controle sem fio", "headset gamer"]),
    ("Câmeras e Drones", ["câmera de segurança wifi", "drone com câmera"]),
    ("Casa e Decoração", ["organizador cozinha", "luminária led"]),
    ("Esportes e Atividades ao Ar Livre", ["garrafa térmica", "tapete de yoga"]),
    ("Papelaria", ["caderno inteligente", "caneta marca texto"]),
    ("Hobbies e Coleções", ["blocos de montar", "quebra-cabeça"]),
    ("Computadores e Acessórios", ["mouse sem fio", "teclado mecânico"]),
    ("Peças e Acessórios para Veículos", ["suporte celular carro", "aspirador automotivo"]),
    ("Saúde", ["massageador elétrico", "balança digital"]),
    ("Beleza", ["kit skincare", "escova secadora"]),
]
STATE_TTL = 15 * 60  # seconds a connect attempt stays valid


def ensure_user(client: firestore.Client, uid: str, email: str, name: str | None) -> None:
    """Create the person on first sign-in; later sign-ins only refresh the email and name."""
    ref = client.collection("users").document(uid)
    try:  # create() fails if the doc exists, so two tabs signing in at once make one person and one set of niches
        ref.create({"email": email, "name": name, "post_seq": 0, "drafts_per_day": DEFAULT_DRAFTS_PER_DAY,
                    "settings": {}})
    except AlreadyExists:
        ref.set({"email": email, "name": name}, merge=True)
        return
    batch = client.batch()
    for name, keywords in DEFAULT_NICHES:
        batch.set(ref.collection("niches").document(), {"name": name, "keywords": keywords, "enabled": True})
    batch.commit()


def all_uids(client: firestore.Client) -> list[str]:
    return sorted(doc.id for doc in client.collection("users").list_documents())


def user(db: Db) -> dict:
    return decode(db.user_ref().get().to_dict() or {})


def update_user(db: Db, fields: dict) -> None:
    db.user_ref().set(encode(fields), merge=True)


def get_setting(db: Db, key: str, default: dict | None = None) -> dict:
    value = (user(db).get("settings") or {}).get(key)
    return dict(value) if value is not None else dict(default or {})


def put_setting(db: Db, key: str, value: dict | None) -> None:
    db.user_ref().set({"settings": {key: firestore.DELETE_FIELD if value is None else encode(value)}}, merge=True)


def get_secret(db: Db, name: str) -> dict:
    return decode(db.col("private").document(name).get().to_dict() or {})


def put_secret(db: Db, name: str, value: dict | None) -> None:
    ref = db.col("private").document(name)
    if value is None:
        ref.delete()
    else:
        ref.set(encode(value))


def put_oauth_state(client: firestore.Client, state: str, uid: str, provider: str) -> None:
    client.collection("oauthStates").document(state).set({"uid": uid, "provider": provider, "at": time.time()})


def take_oauth_state(client: firestore.Client, state: str, provider: str) -> str | None:
    """The person a connect attempt belongs to. One use only: the state is gone after this call."""
    if not state:
        return None
    ref = client.collection("oauthStates").document(state)

    @firestore.transactional
    def take(tx) -> dict | None:  # read and delete together: a double submit can't use it twice
        data = ref.get(transaction=tx).to_dict()
        tx.delete(ref)
        return data

    data = take(client.transaction())
    if not data or data.get("provider") != provider or time.time() - data.get("at", 0) > STATE_TTL:
        return None
    return data.get("uid")


def delete_old_oauth_states(client: firestore.Client, before: float) -> int:
    """Connect attempts nobody finished (they expire after 15 minutes anyway)."""
    old = list(client.collection("oauthStates").where(filter=FieldFilter("at", "<", before)).limit(400).stream())
    batch = client.batch()
    for snap in old:
        batch.delete(snap.reference)
    if old:
        batch.commit()
    return len(old)
