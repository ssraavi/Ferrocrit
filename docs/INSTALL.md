# Use Ferrocrit in a project

You need Blood 0.0.30 and Clang 16 or newer. Create a project and replace its
`package.blood`:

```sh
blood new shop
cd shop
```

```blood
Package {
    name: "shop"
    version: "0.1.0"
    toolchain: "0.0.30"
    entry: "shop.main"
    deps: [
        Dep {
            name: "ferro.core"
            source: .Git {
                url: "https://github.com/ssraavi/Ferrocrit"
                tag: "v0.1.0"
                path: "core"
            }
            caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]
        }
        Dep {
            name: "ferro.openapi"
            source: .Git {
                url: "https://github.com/ssraavi/Ferrocrit"
                tag: "v0.1.0"
                path: "openapi"
            }
            caps: []
        }
        Dep {
            name: "ferro.orm"
            source: .Git {
                url: "https://github.com/ssraavi/Ferrocrit"
                tag: "v0.1.0"
                path: "orm"
            }
            caps: [.Clock]
        }
        Dep {
            name: "ferro.validation"
            source: .Git {
                url: "https://github.com/ssraavi/Ferrocrit"
                tag: "v0.1.0"
                path: "validation"
            }
            caps: []
        }
        Dep {
            name: "http"
            source: .Blood
            caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler]
        }
        Dep { name: "sql", source: .Blood, caps: [.Clock] }
        Dep { name: "tls", source: .Blood, caps: [.Fs] }
    ]
    grants: [
        Grant { via: ["http", "schedule"], source: .Blood, caps: [.Clock] }
        Grant {
            via: ["http", "tls.io"]
            source: .Blood
            caps: [.Fs, .Net]
        }
    ]
}
```

`caps` lists what each package may use, such as the network. Then copy
[`main.blood`](../examples/hello_world/main.blood) of the smallest example,
change its namespace to `shop`, and start it:

```sh
blood pkg lock
blood run shop.main
```

Add the other packages the same way, with the `caps` of their `package.blood`.
`blood pkg lock` prints the `Grant`s that are missing.
