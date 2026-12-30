# PL-Filter-DV-MULTI-Design-001

Checks a circuit board in the order in which it is made: circuit diagram, layout, simulation, tracks, files for the factory.
A mistake in the diagram ends the run, because the later steps would only repeat it. **It orders nothing.**

It needs KiCad, ngspice, and Gerbv, and for the tracks FastHenry and FastCap (`lnxdev-cli install copper`).

Ask the AI agent to run `PL-Filter-DV-MULTI-Design-001`. In a terminal, where it comes after all agents and issues:

```bash
lnxdev-cli run PL-Filter-DV-MULTI-Design-001
```

## Steps

Board: `NoBoard`. One after another; a step that fails ends the run.

| Step | What it does | ID |
|---|---|---|
| `diagram` | ERC: mistakes in the circuit diagram | `DV-ERC-001` |
| `same_design` | The layout has the parts and connections of the diagram | `DV-DRC-002` |
| `layout` | DRC: mistakes in the layout | `DV-DRC-001` |
| `simulation` | The circuit does what it should | `DV-SIM-003`, `DV-SIM-002` |
| `tracks` | Impedance of the tracks, and overshoot of a fast signal | `DV-SIM-005`, `DV-SIM-006` |
| `factory` | The files for the factory are complete and fit together | `DV-DRC-005`, `DV-DRC-004` |
