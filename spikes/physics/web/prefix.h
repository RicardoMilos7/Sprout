// Included before every Jolt file of the browser build. A vtable that names a
// function with an incomplete result type (TransformedShape, in two files) would
// get a wrong WebAssembly signature, and a call through it would trap.
#include <type_traits>
#include <Jolt/Jolt.h>
#include <Jolt/Physics/Collision/TransformedShape.h>
