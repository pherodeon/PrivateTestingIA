# Beelink

Requiere DailyPlanet accesible: poner `NEWS_DATABASE_URL` en `~/senti/senti.env`.

```bash
cp deploy/senti-*.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now senti-ingest.timer senti-score.timer
loginctl enable-linger "$USER"
```

Sin probar en el Beelink. No se ha comparado la puntuacion entre equipos (regla del 99 %).
