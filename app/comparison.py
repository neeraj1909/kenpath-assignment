"""Compare values entered from two fictional sources without interpreting them."""


def compare_plot(deed_plot: str | None, record_plot: str | None) -> str:
    """Return match, different or unknown; whitespace is the only normalization.

    This comparison does not verify either source or establish ownership.
    """
    deed = ' '.join((deed_plot or '').split())
    record = ' '.join((record_plot or '').split())
    if not deed or not record:
        return 'unknown'
    return 'match' if deed == record else 'different'
