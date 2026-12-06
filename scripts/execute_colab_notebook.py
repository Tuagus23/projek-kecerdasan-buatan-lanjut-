"""Entry point kompatibel untuk validasi lokal notebook OOP."""

if __package__:
    from .validate_oop_notebook import main
else:
    from validate_oop_notebook import main


if __name__ == "__main__":
    main()
