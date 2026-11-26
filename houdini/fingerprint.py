
import paramiko

from houdini.bootstrap import (
    HOST_KEY_PATH,
    get_fingerprint,
)


def main():
    if not HOST_KEY_PATH.exists():
        print("No Houdini host key has been generated.")
        return

    key = paramiko.RSAKey.from_private_key_file(
        str(HOST_KEY_PATH)
    )

    print(get_fingerprint(key))


if __name__ == "__main__":
    main()
