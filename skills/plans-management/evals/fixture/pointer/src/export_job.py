def export(records, sink):
    """Write each record to the sink; one failed write aborts the export."""
    for record in records:
        sink.write(record)
