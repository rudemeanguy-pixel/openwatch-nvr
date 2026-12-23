# Security

OpenWatch is a self-hosted camera recorder. Treat the recorder computer, its `data/` folder, and any tunnel URL as sensitive.

## Reporting

If you find a vulnerability, open a private report with the repository owner. Do not file a public issue that includes exploit details, passwords, tokens, or camera addresses.

## Defaults

- There is no default production password. The first visit creates the admin account.
- Camera bridge credentials are stored encrypted under `data/`.
- The web viewer and Android app may call a recorder only from origins listed in `OPENWATCH_CORS_ORIGINS`.
- Do not expose the recorder to the internet except through a tunnel or reverse proxy you control, and keep login enabled.
