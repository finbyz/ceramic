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


