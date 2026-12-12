# Recovering C++ objects and dispatch

Use this when an offset, implicit argument, cleanup path or indirect call is driving a mismatch.
Work under the target compiler, memory model, packing and headers. Treat these as probes for
that ABI. Do not transplant a modern compiler's object layout.

## Find the owner before inventing a class

Track the actual receiver back from the call. Distinguish the address of an embedded object
from a loaded pointer to a separate object. Record each adjustment, including those inside
a thunk. An offset observed from a base subobject is relative to that subobject.

| Observation | Competing explanation | Discriminator |
|---|---|---|
| Table read through an object | C callback table, external interface or virtual dispatch | Find who installs the table, who constructs the receiver and how each caller passes it |
| Two receiver offsets in one allocation | Embedded member, secondary base or adjusted pointer | Follow construction and destruction in order, and check whether a thunk forwards an adjusted receiver |
| Several slots point at one address | Shared implementation, stub or folded bodies | Resolve each slot independently through fixups and callers. Preserve slot order and count shared bytes once |
| Extra argument or cleanup | Structure return, destructor variant, exception cleanup or wrong prototype | Compare call sites that consume the result differently, normal exits and unwind paths |
| Wide load at a suspected field | Narrow value read in a wider operation | Trace the mask and consumer, then find an independent store, array stride or size constraint |

For each proposed field write down the base, offset, access width, observed operations and
a second constraint. Use allocation size cautiously, since it can include a tail or wrapper.
Identify unobserved gaps explicitly. Do not assign arbitrary semantic names to padding.

## Test a declaration

1. Recover the smallest supported declaration in scratch. Check packing, inheritance, method
   qualifiers, calling convention and return convention against available symbols and callers.
   Preserve uncertain names. Keep external SDK interfaces separate from application classes.
2. For each candidate table record the address used as the dispatch base, slot displacement,
   target, thunk adjustment and ultimate body. For example, on a proven four-byte pointer
   table, a call through byte offset `0x18` selects zero-based slot 6 from that base. It says
   nothing alone about the start of the allocation or the method's name.
3. Compile a normal caller and a lifecycle operation in the real TU where possible. Predict
   receiver adjustment, argument cleanup, table writes and any unwind records. Change one
   assumption, such as embedded member versus pointer, and check for the extra load. If both
   fit, use another consumer. An optimized direct call alone cannot exclude a virtual method.
4. Verify table data, ordered targets, thunks and methods at their own proof levels. Check the
   full dependent set before changing a shared declaration. A synthetic offset cast can locate
   a mismatch in scratch but cannot establish a class layout.

## A false positive to keep

In the Win32 VC5 Blupi investigation, repeated pointers in application data looked promising.
The related source offered no matching class hierarchy. The indirect calls in `CPixmap::Create`
followed `DirectDrawCreate` and matched DirectDraw interface operations. Verify the SDK interface
before adding virtuals to `CPixmap`. See `blupi_recon@61c96b3:docs/ANCESTRY_PLANETBLUPI.md`
and [VC5 code generation and folding](compilers/msvc-win32.md).
