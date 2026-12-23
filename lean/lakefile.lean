import Lake
open Lake DSL

package «foundry» where
  version := v!"0.1.0"

@[default_target]
lean_lib «Foundry» where
  roots := #[`Foundry.Basic]
