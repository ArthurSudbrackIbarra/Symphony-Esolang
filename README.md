# Symphony Esolang

Annotations:

- Stack-based esoteric programming language.

===

Note,Velocity,Staccato (Short < 1000ms),Tenuto (Long ≥ 1000ms)
C,v1: Pianissimo,Push 0.,Push -1.
,v2: Piano,Push 1.,Push 2.
,v3: Mezzo,Push 10.,Push 16 (Hex base).
,v4: Forte,Push 100.,Push 256 (Byte base).
D,v1: Pianissimo,Increment top by 1.,Add 2 to top.
,v2: Piano,Decrement top by 1.,Subtract 2 from top.
,v3: Mezzo,Add (a + b).,Modulo (a % b).
,v4: Forte,Multiply (a _ b).,Power (a ^ b).
E,v1: Pianissimo,Sign flip (x _ -1).,Bitwise NOT.
,v2: Piano,Absolute value.,Square root.
,v3: Mezzo,Subtract (a - b).,Bitwise XOR.
,v4: Forte,Divide (a // b).,Bitwise AND.
F,v1: Pianissimo,Input integer.,Input string (first char).
,v2: Piano,Input char (ASCII).,Read file.
,v3: Mezzo,Output integer.,Output hexadecimal.
,v4: Forte,Output char (ASCII).,Output binary.
G,v1: Pianissimo,Pop top.,Pop top two.
,v2: Piano,Clear stack.,Move bottom element to top.
,v3: Mezzo,Duplicate top.,Over (copy 2nd to top).
,v4: Forte,Swap top two.,Rotate top three.
A,v1: Pianissimo,Jump if zero.,Jump if not zero.
,v2: Piano,Jump if negative.,Jump if positive.
,v3: Mezzo,Jump if equal (pop 2).,Jump if not equal (pop 2).
,v4: Forte,Unconditional jump.,Call subroutine.
B,v1: Pianissimo,Comparison: Equals.,Comparison: Not equals.
,v2: Piano,Comparison: Less than.,Comparison: Less or equal.
,v3: Mezzo,Comparison: Greater than.,Comparison: Greater or equal.
,v4: Forte,Logical AND.,Logical OR.

===

- A New Idea: "Chords" as Macros
