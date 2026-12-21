# Private encrypted comparison

FeeRoute implements a two-provider CoFHE comparison for a synthetic GBP bill. Each round has its own contract, operator, two allowlisted provider wallets and one designated viewer. The public terms are the bill in pence, dates and the two eligible receipt promises. Providers submit encrypted INR debits in paise. Use fresh synthetic identifiers and public test offers for the demonstration.

## Compile and test locally

From `private`, use Node 22 and the committed npm lockfile.

```powershell
npm.cmd ci
npm.cmd run compile
npm.cmd test
```

The default suite uses chain 31337 and the official CoFHE mock contracts. It covers the minimum in both directions, a stable tie, viewer-only outputs, submission permissions, term binding, duplicate submission, replay across rounds, expiry, cancellation and late receipt. Mock decryption demonstrates the application flow. Public-testnet confidentiality and wallet interoperability require a separate run.

The managed Windows host blocked Hardhat's native EDR module. The eight tests also run on an isolated JavaScript EVM with Hardhat 2.20.1 and hardhat-ethers 3.0.6, using the same application Solidity, test file, SDK and compiler. From the project root use the following PowerShell procedure. The alternate runtime is solely for local mock validation.

```powershell
$runner = '.local-tools/portable-contract-tests'
New-Item -ItemType Directory -Force $runner | Out-Null
Copy-Item private/contracts,private/test -Destination $runner -Recurse -Force
Copy-Item private/provider.js,private/hardhat.config.js,private/package.json -Destination $runner -Force
Push-Location $runner
npm.cmd pkg set devDependencies.hardhat=2.20.1 devDependencies.@nomicfoundation/hardhat-ethers=3.0.6
npm.cmd install --legacy-peer-deps
npm.cmd run compile
npm.cmd test
Pop-Location
```

## Round behaviour

`FeeRoutePrivateComparison.sol` registers both providers in the constructor. Their IDs are 3 and 4. The consuming contract address, chain, participants, expiry and eligibility terms are bound to a round. Each provider uses its wallet and the official SDK to encrypt a positive uint64 amount and supply a contract-bound input. The contract compares the encrypted prices using `FHE.lte` and selects the encrypted winning price and ID using `FHE.select`. The lower ID wins a tie. The viewer receives grants only on those two outputs. Other providers cannot call the viewer output method. The operator can cancel an open round. Expiry prevents further submissions and calls to the output method. It cannot erase information the viewer already obtained.

An authorised provider’s FeeRoute role grants access to the submission form. Its wallet must separately match a provider registered on-chain. The app checks the public terms against the contract binding. The authorised viewer creates a self permit and requests decryption. The frontend clears the displayed result on account or network changes. The backend records an interaction only after checking a successful receipt on the configured chain and contract. The chain records participant wallets and public terms. Do not enter real student, institution, bank or private case details as public round inputs.

## Deploy a synthetic round to Ethereum Sepolia

1. Obtain an Ethereum Sepolia RPC URL, test ETH for the deployer and two provider wallets, plus a separate viewer wallet. Use the network supported by the installed SDK. Chain ID is 11155111. [Official compatibility matrix](https://docs.fhenix.io/cofhe/get-started/introduction/compatibility)
2. Prepare a JSON file outside version control. Supply `providers` as an array of two distinct test addresses, `viewer` as a third address, `expiresAt` as a future Unix timestamp in seconds, `exerciseDay` and `deadlineDay` as UTC day numbers, `billPence` as a positive integer and `terms` as two arrays of `[netPence, receiptDay, validThroughDay]`. Take UTC day numbers as the floor of Unix seconds divided by 86400. Each net credit equals the bill and each arrival falls within the exercise window. Choose an expiry within the validity of both quotes.
3. Supply `SEPOLIA_RPC_URL` and `TESTNET_DEPLOY_KEY` through the deployment shell's secret store. Set `ROUND_CONFIG` to the JSON path and `CONFIRM_TESTNET_DEPLOY=yes` when ready to broadcast. From `private`, run:

```powershell
npx.cmd hardhat run scripts/deploy.js --network feeroute-sepolia
```

4. Save the emitted deployment address, chain, block and transaction hash from that run. Check the successful receipt and deployed bytecode against the local build. Configure the **application server** with `SEPOLIA_RPC_URL` and `FEEROUTE_CONTRACT`, and restart it. The deployment key belongs only in the deployment shell.
5. Log in as each authorised provider in distinct browser profiles with its matching wallet. Open Private comparison, connect on Sepolia, enter synthetic public terms and the private amount, and approve each signed submission. Use the viewer wallet to decrypt the two selected outputs. Compare the result to the synthetic expected winner, retain the actual receipts, test a non-viewer and verify the account’s interaction history before classifying the deployment as testnet verified.

No public address or transaction value is prefilled. [CoFHE encryption](https://docs.fhenix.io/cofhe/client-sdk/guides/encrypting-inputs) · [Access control](https://docs.fhenix.io/cofhe/fhe-library/core-concepts/access-control) · [Viewer decryption](https://docs.fhenix.io/cofhe/client-sdk/guides/decrypt-to-view) · [Local Hardhat testing](https://docs.fhenix.io/cofhe/client-sdk/hardhat-plugin/testing)
