"""Lifecycle-only placeholder: never creates a scheduler, pool or GPU job."""
class NoGPU:
    alloc_mode = False
    def cancel_all(self):
        pass
    def poll_and_account(self):
        pass
    def uncharged_final(self):
        return False
