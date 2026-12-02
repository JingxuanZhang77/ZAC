OPENQASM 2.0;
include "qelib1.inc";

// The six-qubit example of the paper's Fig. 4-6, written directly in the
// gate stages that Fig. 4 lists (compile it with "resyn": false).
qreg q[6];

// l1, 1qGate: {q0, q2, q3, q4, q5}
u3(0.1,0.2,0.3) q[0];
u3(0.1,0.2,0.3) q[2];
u3(0.1,0.2,0.3) q[3];
u3(0.1,0.2,0.3) q[4];
u3(0.1,0.2,0.3) q[5];

// l2, Rydberg: g0(q0,q1), g1(q3,q4)
cz q[0],q[1];
cz q[3],q[4];

// l3, 1qGate: {q0, q3, q4}
u3(0.1,0.2,0.3) q[0];
u3(0.1,0.2,0.3) q[3];
u3(0.1,0.2,0.3) q[4];

// l4, Rydberg: g2(q1,q2), g3(q3,q5), g4(q0,q4)
cz q[1],q[2];
cz q[3],q[5];
cz q[0],q[4];
