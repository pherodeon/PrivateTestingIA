def shift(features, days):
    """Placebo temporal: las variables de texto de `days` filas atras (dentro de la misma serie)."""
    return features.shift(days)
