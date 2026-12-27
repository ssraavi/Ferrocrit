# ferro.cache

Keeps values that are expensive to compute.

```blood
fn earnings() -> Vec<Earning> needs { ferro.cache.Store } {
    if ferro.cache.get<Vec<Earning>>("earnings") is .Some(kept) {
        return kept
    }
    let fresh = compute()
    ferro.cache.put("earnings", fresh, 60_000)
    fresh
}

provide { ferro.cache.Store.Memory(10_000) } { ... }
```

`Store.Memory` holds a number of entries and drops the ones not used for
longest. It belongs to one process. `Store.None` switches caching off.

`Store.read`, `write`, `remove` and `clear` work on text. To keep values
elsewhere, write your own layer of `Store`.
