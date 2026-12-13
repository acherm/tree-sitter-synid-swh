import sys


def main(argv):
    for arg in argv[1:]:
        print(arg.upper())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
