# -*- coding: utf-8 -*-
from __future__ import unicode_literals

__version__ = '0.0.1'

#NewV16: Ensure customer_query is attached to erpnext.controllers.queries for backward compatibility
try:
	import erpnext.controllers.queries
	from ceramic.controllers.queries import customer_query
	erpnext.controllers.queries.customer_query = customer_query
except Exception:
	pass


def ensure_monkey_patches():
	"""NewV16: hooks are read from the Redis cache, so ceramic.hooks (which applies the
	module-level monkey patches) is not always imported in a web or job worker.
	Registered as before_request / before_job; the import runs the patches once per process."""
	import ceramic.hooks  # noqa: F401
