# NCA to NSP Repacker

<img src="assets/icon.png" width="96" alt="Repacker icon">

An offline utility that packages existing Nintendo Content Archives into an NSP container without changing their contents.

## Download

Download the portable Windows x64 executable from [Releases](../../releases/latest). No installation or Python required. Verify its SHA-256 checksum against the release notes.

## Use

1. Add files or select a folder.
2. Choose an output NSP filename.
3. Confirm that you have the legal right to package the files.
4. Select **Create verified NSP**.

Select matching archives for one title or update. Include the corresponding metadata and authorized ticket or certificate files where applicable.

## Features

- File and folder selection, progress display and cancellation.
- Lossless PFS0 packaging with SHA-256 verification.
- Free-space checks and overwrite protection.
- No network access, telemetry or decryption.

## Limitations

Verification checks container structure and file integrity, not game completeness or playability. The program does not validate encrypted metadata, licenses or signatures. Split files and recursive folder discovery are unsupported.

## Legal and license

Use only content you have the legal right to process. We do not condone piracy, unauthorized distribution or circumvention of access controls.

See [LEGAL.md](LEGAL.md), the [MIT License](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.txt). The project is independent of Nintendo and emulator developers.
