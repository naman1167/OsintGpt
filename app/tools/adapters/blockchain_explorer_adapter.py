from abc import abstractmethod

from app.tools.adapters.crypto_format_base import CryptoLookupResult
from app.tools.osint_base import OSINTToolInput, OSINTToolOutput, OSINTToolProvider


class ReadOnlyBlockchainExplorerAdapter(OSINTToolProvider):
    """
    Abstract base provider class for read-only public blockchain explorers.
    Strictly prohibits transaction signing, broadcasting, modifying, or wallet interactions.
    """

    @abstractmethod
    async def lookup_address(self, address: str, tool_input: OSINTToolInput) -> CryptoLookupResult:
        """Fetch read-only public balance and transaction count from public explorer."""
        pass

    @abstractmethod
    async def lookup_transaction(
        self, tx_hash: str, tool_input: OSINTToolInput
    ) -> CryptoLookupResult:
        """Fetch read-only public transaction confirmation and fee metadata."""
        pass

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        raise NotImplementedError("Subclasses must implement execute method.")
