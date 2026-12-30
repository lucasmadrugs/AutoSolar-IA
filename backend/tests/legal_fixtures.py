"""Payload explícito para os cadastros sintéticos da suíte."""
from app.services.legal_acceptance import CURRENT


def accepted_documents():
    return [
        dict(document=name, version=version, sha256=digest, accepted=True)
        for name, (version, digest) in CURRENT.items()
    ]
