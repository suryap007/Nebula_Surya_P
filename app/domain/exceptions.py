class DomainError(Exception):
    """Base exception for all domain errors."""
    code: str = "DOMAIN_ERROR"
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message

class ProductNotFoundError(DomainError):
    code = "PRODUCT_NOT_FOUND"

class AmbiguousProductError(DomainError):
    code = "AMBIGUOUS_PRODUCT"
    def __init__(self, message: str, matches: list = None):
        super().__init__(message)
        self.matches = matches or []

class InsufficientStockError(DomainError):
    code = "INSUFFICIENT_STOCK"
    def __init__(self, message: str, available_quantity: float = 0):
        super().__init__(message)
        self.available_quantity = available_quantity

class InvalidQuantityError(DomainError):
    code = "INVALID_QUANTITY"

class InvalidPaymentError(DomainError):
    code = "INVALID_PAYMENT"

class BillNotFoundError(DomainError):
    code = "BILL_NOT_FOUND"

class BillAlreadyFinalizedError(DomainError):
    code = "BILL_ALREADY_FINALIZED"

class CustomerNotFoundError(DomainError):
    code = "CUSTOMER_NOT_FOUND"

class KhataTransactionNotFoundError(DomainError):
    code = "KHATA_TRANSACTION_NOT_FOUND"

class InvalidGSTConfigurationError(DomainError):
    code = "INVALID_GST_CONFIGURATION"

class DuplicateRequestError(DomainError):
    code = "DUPLICATE_REQUEST"

class ConcurrentUpdateError(DomainError):
    code = "CONCURRENT_UPDATE"

class DocumentGenerationError(DomainError):
    code = "DOCUMENT_GENERATION_FAILED"
