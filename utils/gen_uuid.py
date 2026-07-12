# -*- coding: utf-8 -*-

import uuid


def _gen_uuid():
    """Return a random UUID4 as a string.

    Used to stamp staged orders with a stable, source-independent identifier
    so records coming from different e-commerce platforms can be de-duplicated
    and traced back to their origin.
    """
    return str(uuid.uuid4())

