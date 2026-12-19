#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Utilidades compartidas de normalización de texto."""
import unicodedata

def sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
