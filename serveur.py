from datetime import datetime
import socket
import sqlite3
import threading

HOST = "127.0.0.1"
PORT = 4020
DB_PATH = "chat.db"

PROMPT_PSEUDO = "Choisissez un pseudo >"
PROMPT_MENU = "1 : écrire un message   2 : voir la conversation   3 : qui est là >"
PROMPT_MESSAGE = "Votre message >"

conversation: list[str] = []
pseudos_connectes: set[str] = set()

etat_lock = threading.Lock()
db_lock = threading.Lock()


def initialiser_base() -> None:
    with db_lock:
        conn_db = sqlite3.connect(DB_PATH)
        try:
            conn_db.execute(
                """
                CREATE TABLE IF NOT EXISTS conversation (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ligne TEXT NOT NULL
                )
                """
            )
            cur = conn_db.execute("SELECT ligne FROM conversation ORDER BY id ASC")
            lignes_chargees = [row[0] for row in cur.fetchall()]
            conn_db.commit()
        finally:
            conn_db.close()

    with etat_lock:
        conversation.clear()
        conversation.extend(lignes_chargees)


def sauvegarder_ligne_db(ligne: str) -> None:
    with db_lock:
        conn_db = sqlite3.connect(DB_PATH)
        try:
            conn_db.execute("INSERT INTO conversation (ligne) VALUES (?)", (ligne,))
            conn_db.commit()
        finally:
            conn_db.close()


def ajouter_evenement(ligne: str) -> None:
    with etat_lock:
        conversation.append(ligne)
    sauvegarder_ligne_db(ligne)
    print(ligne, flush=True)


def lire_conversation() -> list[str]:
    with etat_lock:
        return list(conversation)


def essayer_reserver_pseudo(candidat: str) -> bool:
    with etat_lock:
        if candidat in pseudos_connectes:
            return False
        pseudos_connectes.add(candidat)
        return True


def liberer_pseudo(pseudo: str) -> None:
    with etat_lock:
        pseudos_connectes.discard(pseudo)


def lister_connectes() -> list[str]:
    with etat_lock:
        return sorted(pseudos_connectes)


def envoyer_lignes(conn: socket.socket, lignes: list[str], invite: str) -> None:
    for ligne in lignes:
        conn.sendall((ligne + "\n").encode("utf-8"))
    conn.sendall((invite + "\n").encode("utf-8"))


def nettoyer_message(texte: str) -> str:
    return texte.rstrip(" >").strip()


def gerer_client(conn: socket.socket, addr: tuple[str, int]) -> None:
    pseudo: str | None = None
    f = conn.makefile("r", encoding="utf-8", newline="\n")

    try:
        envoyer_lignes(conn, [], PROMPT_PSEUDO)

        while True:
            raw = f.readline()
            if raw == "":
                return

            candidat = raw.rstrip("\r\n").strip()
            if not candidat:
                envoyer_lignes(conn, ["Pseudo invalide."], PROMPT_PSEUDO)
                continue

            if not essayer_reserver_pseudo(candidat):
                envoyer_lignes(conn, ["Ce pseudo est déjà connecté."], PROMPT_PSEUDO)
                continue

            pseudo = candidat
            break

        ajouter_evenement(f"*** {pseudo} s'est connecté(e)")
        envoyer_lignes(conn, [f"Bienvenue {pseudo} !"], PROMPT_MENU)

        while True:
            raw = f.readline()
            if raw == "":
                break

            choix = raw.rstrip("\r\n").strip()

            if choix == "1":
                envoyer_lignes(conn, [], PROMPT_MESSAGE)
                raw_msg = f.readline()
                if raw_msg == "":
                    break

                msg = nettoyer_message(raw_msg.rstrip("\r\n"))
                if not msg:
                    envoyer_lignes(conn, ["Message vide."], PROMPT_MENU)
                else:
                    horodatage = datetime.now().strftime("%H:%M")
                    ajouter_evenement(f"[{horodatage}] {pseudo} : {msg}")
                    envoyer_lignes(conn, ["Message envoyé."], PROMPT_MENU)

            elif choix == "2":
                historique = lire_conversation()
                lignes_conv = ["--- conversation ---"]
                if historique:
                    lignes_conv.extend(historique)
                else:
                    lignes_conv.append("(vide)")
                lignes_conv.append("--- fin ---")
                envoyer_lignes(conn, lignes_conv, PROMPT_MENU)

            elif choix == "3":
                connectes = lister_connectes()
                lignes_cmd = ["--- connectés ---"]
                if connectes:
                    lignes_cmd.extend(connectes)
                else:
                    lignes_cmd.append("(aucun)")
                lignes_cmd.append("--- fin ---")
                envoyer_lignes(conn, lignes_cmd, PROMPT_MENU)

            else:
                envoyer_lignes(conn, ["Choix invalide."], PROMPT_MENU)

    except OSError:
        pass
    finally:
        try:
            f.close()
        except OSError:
            pass
        try:
            conn.close()
        except OSError:
            pass
        if pseudo is not None:
            liberer_pseudo(pseudo)
            ajouter_evenement(f"*** {pseudo} s'est déconnecté(e)")


def demarrer_serveur() -> None:
    initialiser_base()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen()
    print(f"Serveur en écoute sur {HOST}:{PORT}", flush=True)

    try:
        while True:
            conn, addr = srv.accept()
            t = threading.Thread(target=gerer_client, args=(conn, addr), daemon=True)
            t.start()
    except KeyboardInterrupt:
        print("\nArrêt du serveur.", flush=True)
    finally:
        srv.close()


if __name__ == "__main__":
    demarrer_serveur()