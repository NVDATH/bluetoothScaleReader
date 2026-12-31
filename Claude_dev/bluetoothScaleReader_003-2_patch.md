@@@ PATCH 1/1 | .github/workflows/build_addon.yml | Repeat the formatters until they agree
@@@ OLD
        uv run prek run --all-files || true
@@@ NEW
        # The two formatters can need several passes to agree.
        for pass in 1 2 3 4 5; do
          uv run prek run --all-files && break
        done
@@@ END
