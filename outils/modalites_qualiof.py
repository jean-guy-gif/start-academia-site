"""Rend les modalités QualiOF dans les pages."""
from html import escape


def libelle_modalite(modalite, emplacement):
    return f'<span data-qualiof-modalite="{emplacement}">{escape(modalite["libelle"])}</span>'
