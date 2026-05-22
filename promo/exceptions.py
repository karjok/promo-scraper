class PromoScraperError(Exception):
    pass

class NetworkError(PromoScraperError):
    pass

class ParseError(PromoScraperError):
    pass

class APIError(PromoScraperError):
    pass
