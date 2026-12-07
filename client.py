import socket
import sys

HOST = "127.0.0.1"
PORT = 4020


def est_invite(ligne: str) -> bool:
    return ligne.endswith(" >")


def demarrer_client() -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((HOST, PORT))
    except ConnectionRefusedError:
        print("Connexion refusée : le serveur n'est pas lancé.", file=sys.stderr)
        return

    f = sock.makefile("r", encoding="utf-8", newline="\n")

    try:
        while True:
            invite_recue: str | None = None
            while True:
                raw = f.readline()
                if raw == "":
                    print("\nDéconnecté du serveur.")
                    return

                ligne = raw.rstrip("\r\n")
                if est_invite(ligne):
                    invite_recue = ligne
                    break
                print(ligne, flush=True)

            try:
                reponse = input(f"{invite_recue} ")
            except EOFError:
                print()
                break

            sock.sendall((reponse + "\n").encode("utf-8"))

    except KeyboardInterrupt:
        print()
    except OSError as exc:
        print(f"\nErreur réseau : {exc}", file=sys.stderr)
    finally:
        try:
            f.close()
        except OSError:
            pass
        try:
            sock.close()
        except OSError:
            pass


if __name__ == "__main__":
    demarrer_client()