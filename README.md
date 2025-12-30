# Symphony Esolang

Annotations:

- Stack-based esoteric programming language.

===

Note Velocity Symphony Instruction Description
C PIANISSIMO Push 0 Common for initializing counters.
PIANO Push 1 Binary/Increment base.
MEZZO Push 10 Standard decimal base.
FORTE Push 100 Large value jumps.
D PIANISSIMO Increment stack[-1] += 1
PIANO Decrement stack[-1] -= 1
MEZZO Add b = pop(), a = pop(), push(a + b)
FORTE Multiply b = pop(), a = pop(), push(a _ b)
E PIANISSIMO Sign Flip stack[-1] _= -1
PIANO Absolute stack[-1] = abs(stack[-1])
MEZZO Subtract b = pop(), a = pop(), push(a - b)
FORTE Divide b = pop(), a = pop(), push(a // b)
F PIANISSIMO Input Int Read integer from console to stack.
PIANO Input Char Read char (ASCII) to stack.
MEZZO Output Int Print stack.pop() as number.
FORTE Output Char Print stack.pop() as ASCII character.
G PIANISSIMO Pop Remove top element.
PIANO Clear Stack Wipe all data (Reset instrument).
MEZZO Duplicate Copy top element.
FORTE Swap Swap top two elements.
A PIANISSIMO Jump If Zero Jump to label if pop() == 0.
PIANO Jump If Neg Jump to label if pop() < 0.
MEZZO Jump Not Zero Jump to label if pop() != 0.
FORTE Jump Always Unconditional jump.
B ANY Label Defines a jump target.

===

- A New Idea: "Chords" as Macros
