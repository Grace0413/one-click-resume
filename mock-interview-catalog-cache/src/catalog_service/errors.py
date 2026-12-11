"""Errors understood by service adapters."""


class CatalogError(Exception):
    code = "catalog_error"


class InvalidRequest(CatalogError):
    code = "invalid_request"


class ProductNotFound(CatalogError):
    code = "product_not_found"


class CustomerNotFound(CatalogError):
    code = "customer_not_found"


class ProductUnavailable(CatalogError):
    code = "product_unavailable"
