import sys


def eprint(*args, sep=" ", end="\n", flush=False):
    """
    Print objects to standard error, behaving exactly like the built-in print().

    This function accepts any number of positional arguments and supports the
    same keyword arguments as print(): sep, end, and flush. All output is sent
    to sys.stderr instead of sys.stdout.
    """
    print(*args, sep=sep, end=end, file=sys.stderr, flush=flush)
