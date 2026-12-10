"""Review sandbox disputes and reconcile sandbox refunds from a trusted operator shell."""

import argparse
import getpass
from uuid import UUID

from app.features.payments.application import complete_refund, resolve_dispute


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("booking_id", type=UUID)
    parser.add_argument("action", choices=("resume", "refund", "settle-refund"))
    arguments = parser.parse_args()
    actor = getpass.getuser()
    if arguments.action == "settle-refund":
        complete_refund(arguments.booking_id, actor)
    else:
        resolve_dispute(arguments.booking_id, actor, arguments.action)


if __name__ == "__main__":
    main()
